# The Breakdown

A free morning news brief. Anyone can open it on their phone, pick topics, and get 4 to 5
checked stories each morning, to read or listen to. No account, no tracking, no cost to readers
or to you.

## How it works

```
5 AM job (GitHub Actions, free)                       Phone (free web app)
---------------------------------                     ------------------------------
1. Read ~25 news feeds (last 36 h)                    Downloads web/stories.json
2. AI groups headlines into stories, ranks them       Picks 4-5 stories for the
3. Code enforces: 2 independent sites                 reader's topics, on the phone
   or 1 primary source, or the story is held          Biggest story first
4. AI writer: short storytelling breakdown            Read, or listen with the
5. Code: links open, no copied wording                phone's own voice
   Chief editor (a different AI model) checks         Keeps news 48 hours at most
   every fact against the sources. 1 rewrite,
   then held.
6. Writes web/stories.json and publishes the app
```

- **Topics:** 26 topics in three groups (business and tech, world and politics, life), fed by about 50 news feeds
  including India, China, Europe, the Middle East, Latin America and Africa. People can also type their own
  requests. The app maps them to topics, asks "did you mean" when unsure (for example "hindi news"), and
  otherwise matches stories that mention the words.
- **Free AI:** Groq's free tier. The writer is `openai/gpt-oss-120b` and the chief editor is
  `qwen/qwen3.8-27b`, so a different model checks every story. A normal day uses roughly 50 to 60
  requests and well under 200,000 tokens per model. Free-tier limits can change: if Groq lowers them,
  set the repository variable `BREAKDOWN_MAX_STORIES` lower (default 20).
- **Paid option (not needed):** set the repository variable `BREAKDOWN_PROVIDER` to `anthropic`
  and add an `ANTHROPIC_API_KEY` secret to use Claude instead.
- **Privacy:** readers' topics and settings stay in their phone's storage. The app sends nothing
  anywhere. Every phone downloads the same file, so the server can't tell what anyone follows.
  GitHub Pages, the free host, may keep standard web server logs.
- **Hosting:** GitHub Pages is free for public repositories, so this code will be public.
  The Groq key stays private as a repository secret.

## Files

| Path | What it is |
|---|---|
| `web/index.html` | The app |
| `web/stories.json` | Today's edition (written by the job; starts as a sample) |
| `web/sw.js`, `web/manifest.webmanifest`, `web/icon*` | Offline use, 48-hour limit, home screen icon |
| `pipeline/refresh.py` | The 5 AM job (Python standard library only) |
| `pipeline/feeds.json` | News sources. `outlet` = newsroom, `primary` = original record |
| `pipeline/test_offline.py` | Test with fake feeds and a fake AI: `python -I pipeline/test_offline.py` |
| `.github/workflows/daily.yml` | Runs the job every morning and publishes the app |

## One-time setup (about 15 minutes)

1. **GitHub:** sign in or create a free account at github.com. Create a new **public** repository
   named `the-breakdown` and add every file in this folder, including the `.github` folder.
2. **Groq:** create a free account at console.groq.com and make an API key.
3. **Add the key:** in the repository, open Settings > Secrets and variables > Actions >
   New repository secret. Name: `GROQ_API_KEY`. Value: the key. (Never paste the key anywhere else.)
4. **Turn on the website:** Settings > Pages > Build and deployment > Source: **GitHub Actions**.
5. **First run:** Actions tab > Daily edition > Run workflow. It takes about 10 minutes.
6. **Open it:** `https://<your-username>.github.io/the-breakdown/`. On a phone, use
   Share > Add to Home Screen (iPhone) or the menu > Install app (Android).

After that it runs every morning on its own. If a run fails (for example, too few stories pass the
checks), GitHub emails you and yesterday's edition stays up. After 48 hours without a new edition,
the app shows "Today's Breakdown isn't ready yet" instead of old news.

## Adjusting

- Add or remove news sources in `pipeline/feeds.json`.
- Repository variables (Settings > Secrets and variables > Actions > Variables):
  `BREAKDOWN_MAX_STORIES` (default 20), `BREAKDOWN_WRITER_MODEL`, `BREAKDOWN_EDITOR_MODEL`,
  `BREAKDOWN_PROVIDER` (`groq` or `anthropic`).
- Check which feeds work: `python pipeline/refresh.py --collect` (no key needed).

## Audio

Each build records the edition with **Kokoro**, a free open-source AI voice (Apache 2.0), on the GitHub runner. No paid service is used.
The MP3s go into `web/audio/` inside the published site only; they are never committed, so the site holds just the current edition.
Listeners can switch to their phone's own voice in the Listen tab, and the app falls back to it if a recording is missing.
Change the voice with a repository variable `BREAKDOWN_VOICE` (for example `af_heart`, `af_bella`, `am_michael`).
