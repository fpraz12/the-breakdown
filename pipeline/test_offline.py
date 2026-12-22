"""Offline test: fake feeds, fake article pages and a fake AI. No network, no key.

Run:  python -I pipeline/test_offline.py
"""
import datetime as dt
import email.utils
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import refresh as R  # noqa: E402

now = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))
old = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=5))


def rss(items):
    body = "".join(f"<item><title>{t}</title><link>{l}</link><description>{d}</description><pubDate>{p}</pubDate></item>"
                   for t, l, d, p in items)
    return f'<?xml version="1.0"?><rss><channel>{body}</channel></rss>'


FEEDS = {
    "https://a.test/rss": rss([("Payments network outage hits stores", "https://a.test/outage", "Cards failed for four hours.", now),
                               ("Old story", "https://a.test/old", "x", old)]),
    "https://b.test/rss": rss([("Card payments down nationwide", "https://b.test/outage", "Network blamed a software update.", now),
                               ("Only-one-source rumor", "https://b.test/rumor", "Unconfirmed.", now)]),
    "https://fed.test/rss": rss([("Fed releases minutes", "https://fed.test/minutes", "Minutes of the meeting.", now)]),
}
PAGES = {
    "https://a.test/outage": "<html><body><p>PayLink said card payments failed for four hours on Sunday because of a faulty software update. Service was restored by 10 PM.</p></body></html>",
    "https://b.test/outage": "<html><body><p>A software update at PayLink caused a four-hour outage. No card data was exposed, the company said.</p></body></html>",
    "https://fed.test/minutes": "<html><body><p>The Federal Reserve released the minutes of its December meeting on Monday.</p></body></html>",
}


def fake_fetch(url, timeout=20, limit=0):
    if url in FEEDS:
        return 200, FEEDS[url]
    if url in PAGES:
        return 200, PAGES[url]
    return 404, ""


calls = {"writer": 0, "editor": 0}


def fake_groq(model, system, user, schema):
    if "assignment desk" in system:
        ids = {line.split("|")[1]: line.split("|")[0]
               for line in user.splitlines() if line.startswith("i") and "|" in line}
        pick = lambda word: [v for k, v in ids.items() if word in k]
        return {"stories": [
            {"event": "PayLink payments outage", "item_ids": pick("outage") + pick("Card payments"), "topics": ["fintech", "retail"], "importance": 9, "big": True},
            {"event": "Bank merger rumor", "item_ids": pick("rumor"), "topics": ["fintech"], "importance": 5, "big": False},
            {"event": "Fed minutes", "item_ids": pick("minutes"), "topics": ["economy"], "importance": 6, "big": False},
            {"event": "PayLink card payments outage nationwide", "item_ids": pick("Card payments"), "topics": ["retail"], "importance": 8, "big": False},
            {"event": "Odd topic", "item_ids": pick("minutes"), "topics": ["not-a-topic"], "importance": "x", "big": False},
        ]}
    if "chief editor" in system:
        calls["editor"] += 1
        return {"verdict": "pass", "problems": [], "checks": {k: True for k in
                ["facts_match", "sources_agree", "headline_fair", "neutral_tone", "no_copied_text"]}}
    calls["writer"] += 1
    if calls["writer"] == 1:  # first draft copies a source sentence on purpose
        return {"headline": "Card payments went dark for four hours", "dek": "One bad update stopped checkouts.",
                "paragraphs": ["PayLink said card payments failed for four hours on Sunday because of a faulty software update.", "b", "c"],
                "facts": [{"fact": "four hours", "source_id": "i0"}]}
    return {"headline": "Card payments went dark for four hours", "dek": "One bad update stopped checkouts.",
            "paragraphs": ["Checkouts froze across the country on Sunday evening.",
                           "PayLink blames a faulty software update and says no card data was exposed.",
                           "Service came back by 10 PM, according to the company."],
            "facts": [{"fact": "four hours", "source_id": "i0"}]}


def main():
    tmp = Path(tempfile.mkdtemp())
    feeds = tmp / "feeds.json"
    feeds.write_text(json.dumps({"feeds": [
        {"name": "Outlet A", "url": "https://a.test/rss", "kind": "outlet"},
        {"name": "Outlet B", "url": "https://b.test/rss", "kind": "outlet"},
        {"name": "The Fed", "url": "https://fed.test/rss", "kind": "primary"},
        {"name": "Broken", "url": "https://broken.test/rss", "kind": "outlet"},
    ]}))
    R.FEEDS, R.fetch, R.groq_call, R.MIN_GAP = feeds, fake_fetch, fake_groq, 0
    R.pace("m", 100); assert R.pace("m", 100) is None
    items, health = R.collect()
    assert len(items) == 4, items  # old story dropped
    assert any(h["status"] == 404 for h in health)
    pub, held = R.build(None, items)
    heads = [p["h"] for p in pub]
    assert heads == ["Card payments went dark for four hours", heads[1]] and len(pub) == 2, pub
    assert pub[0]["check"] == "2 independent sources" and pub[0]["big"] and pub[0]["p"] == 9
    assert pub[1]["check"] == "Primary source"
    assert any(h["why"] == "Only one source" for h in held), held
    a = {"site": "a.com", "title": "Nike ends Kevin Durant lifetime deal", "summary": "", "kind": "outlet"}
    b = {"site": "b.com", "title": "Kevin Durant and Nike end lifetime partnership", "summary": "", "kind": "outlet"}
    c = {"site": "c.com", "title": "Fed keeps rates steady", "summary": "", "kind": "outlet"}
    assert R.corroborate([a], "Nike ends Durant deal", [a, b, c]) == [b]
    assert calls["writer"] >= 3, calls  # copied draft was sent back for a rewrite
    assert R.copied("one two three four five six seven eight nine ten", ["x one two three four five six seven eight nine ten y"])
    assert not R.copied("checkouts froze across the country", ["PayLink said card payments failed"])
    assert R.passes_source_rule([{"kind": "outlet", "site": "a.com"}, {"kind": "outlet", "site": "a.com"}])[0] is False
    o = R.order_for_coverage([{"topics": ["ai"], "importance": 9}, {"topics": ["ai"], "importance": 8},
                              {"topics": ["india"], "importance": 3}])
    assert [x["importance"] for x in o] == [9, 3, 8], o
    a1 = R.key_words("US House approves AI chip export bill, China warns of retaliation")
    a2 = R.key_words("Congress passes bill tightening Nvidia chip exports to China")
    assert R.similar(a1, a2)
    assert not R.similar(R.key_words("Fed holds capital buffer for big banks"), R.key_words("Xbox Live outage ends after login failures"))
    print("offline test passed:", len(pub), "published,", len(held), "held; calls", calls)


if __name__ == "__main__":
    main()
