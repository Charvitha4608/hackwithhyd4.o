# Content submission pack

Everything in this folder is a draft. Nothing here has been published anywhere.

| File | What it is | State |
|---|---|---|
| `HUMAN_GUIDE.md` | **Start here.** Step-by-step guide to every part only a human can do | ready |
| `TITLES.md` | 20 article titles + a suggested two-person split | ready, pick one each |
| `article-A-memory-design.md` | Full article, memory-design angle (~1,700 words) | ready, needs your voice + screenshots |
| `article-B-llm-boundary.md` | Full article, LLM-boundary angle (~1,700 words) | ready, needs your voice + screenshots |
| `linkedin-A-memory-design.md` | LinkedIn post for article A (841 chars) | needs the repo + article URLs |
| `linkedin-B-llm-boundary.md` | LinkedIn post for article B (796 chars) | needs the repo + article URLs |
| `video-script.md` | 3-minute running order + 5 titles + description block | ready, needs recording |
| `thumbnail-prompt.md` | The prompt to paste into Nano Banana | ready |
| `images/architecture.svg` | Architecture diagram showing where Hindsight sits | ready |
| `publish-ready/devto-*.md` | The same two articles with Dev.to front matter and loud image placeholders | paste straight in |
| `images/README.md` | The 5 screenshots you need to capture, with exact filenames | — |

Both articles have been checked: neither names the event, neither uses the banned product word,
both carry all three required links, both quote real code from this repo.

## What is still a human job

1. **Names.** The team is **two members** (confirmed 19 Dec), so articles A and B are enough and no
   further angles are needed. Still outstanding: say which member takes A and which takes B.
2. **Screenshots** — see `images/README.md`. Five PNGs, exact filenames, drop them in that folder.
3. **Publish** the articles (Medium / Dev.to / Hashnode / Substack / LinkedIn Articles), then
   paste the URLs into the `<<ARTICLE URL>>` tokens, or tell me the URLs and I'll do it.
4. **Reddit link post** to r/llmdevs, r/sideproject, r/aiagents or r/aimemory — Link post, not
   text, article title + article URL.
5. **Record the video**, generate the thumbnail, upload to YouTube as public.
6. **Post to LinkedIn**: main post has the repo link; first comment is the article URL; second
   comment is the Hindsight repo. Tag Code.in.

## One thing worth fixing before you record

`docs/DECISIONS.md` (19 Dec) records that Hindsight Cloud writes were returning HTTP 402 —
out of prepaid credits — so `--build-banks` wrote 0 of 59 facts and `data/notebook/` currently
holds scoreboard templates, not Hindsight-written mental models.

The articles are unaffected (they describe the completed system, as the brief asks). The **video
is affected**: beat "2:40 — the Notebook" is much stronger reading real Hindsight prose than a
template. If credits are topped up:

```powershell
uv run --project backend python scripts/replay_simulator.py --build-banks --elder all --days 21
uv run --project backend python scripts/replay_simulator.py --dry-run   # restore the committed snapshots
```

The build is idempotent (`document_id = session-<id>`), so a re-run is safe. Note the second
command: `--build-banks` overwrites `data/notebook/` and would break `test_golden_demo` and
`test_replay` until you regenerate.

## Checklist from the brief

- [x] Title is about the idea, not the event
- [x] Opens with something specific, not a generic intro
- [x] Problem explained in concrete terms
- [x] Shows where and how Hindsight is integrated
- [x] Real code snippets from this repo (3 per article)
- [x] A concrete before/after (memory ON vs OFF, with numbers labelled simulated)
- [x] An honest lesson / dead end (the counting-from-recall rewrite; the strict-mode schema bug;
      the failed backfill)
- [x] All three required Hindsight links, as inline markdown with real anchor text
- [ ] Screenshots — yours
- [ ] Published to a public URL — yours
