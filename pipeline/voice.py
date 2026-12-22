#!/usr/bin/env python3
"""The Breakdown: record today's edition with a free, open-source AI voice.

Reads web/stories.json and writes web/audio/:
  intro.mp3, <story id>.mp3 for each story, outro.mp3, and index.json
  ({"edition": date, "voice": name, "clips": {"intro": {"src", "dur"}, ...}}).

The voice is Kokoro-82M (Apache 2.0), run on the GitHub runner's CPU, so it costs nothing.
Audio is not saved in the repository: each build records the current edition, and the site
only ever holds that day's files. The app keeps a copy on the phone for 48 hours at most.

Needs: espeak-ng and ffmpeg (apt), and pip packages kokoro and soundfile.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STORIES = ROOT / "web" / "stories.json"
OUT = ROOT / "web" / "audio"
VOICE = os.environ.get("BREAKDOWN_VOICE") or "af_heart"
SPEED = float(os.environ.get("BREAKDOWN_VOICE_SPEED") or 1.0)
RATE = 24000


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def speakable(text: str) -> str:
    text = text.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", ", ")
    text = re.sub(r"\bU\.S\.", "U.S.", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def story_script(s: dict, n: int, total: int) -> str:
    names = [x["n"] for x in s.get("src", [])]
    who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""
    lead = "First up." if n == 0 else ("And finally." if n == total - 1 else "Next.")
    parts = [lead, s["h"].rstrip(".") + ".", *s["b"]]
    if who:
        parts.append(f"This story was checked against {who}.")
    return speakable(" ".join(parts))


def main() -> int:
    data = json.loads(STORIES.read_text())
    stories = data.get("stories") or []
    if not stories:
        log("No stories, nothing to record.")
        return 0

    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline

    pipe = KPipeline(lang_code="a")
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*"):
        old.unlink()

    def record(name: str, text: str) -> dict:
        chunks = [audio for _, _, audio in pipe(text, voice=VOICE, speed=SPEED)]
        pause = np.zeros(int(RATE * 0.35), dtype=np.float32)
        audio = np.concatenate([np.concatenate([np.asarray(c, dtype=np.float32), pause]) for c in chunks])
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            sf.write(tmp.name, audio, RATE)
            mp3 = OUT / f"{name}.mp3"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp.name, "-ac", "1",
                            "-b:a", "64k", str(mp3)], check=True)
        os.unlink(tmp.name)
        dur = round(len(audio) / RATE, 2)
        log(f"  {name}: {dur:.0f}s")
        return {"src": f"audio/{name}.mp3", "dur": dur}

    label = (data.get("edition") or {}).get("label") or "today"
    clips = {"intro": record("intro", f"Good morning. Here's your Breakdown for {label}.")}
    for n, s in enumerate(stories):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", str(s.get("id", ""))):
            continue
        try:
            clips[s["id"]] = record(s["id"], story_script(s, n, len(stories)))
        except Exception as e:  # one bad story shouldn't stop the rest
            log(f"  {s['id']} failed: {type(e).__name__}: {e}")
    clips["outro"] = record("outro", "That's your Breakdown. You're all caught up. See you tomorrow morning.")

    index = {"edition": (data.get("edition") or {}).get("date"), "voice": VOICE, "clips": clips}
    (OUT / "index.json").write_text(json.dumps(index, indent=1))
    log(f"Recorded {len(clips)} clips, {sum(c['dur'] for c in clips.values()) / 60:.1f} minutes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
