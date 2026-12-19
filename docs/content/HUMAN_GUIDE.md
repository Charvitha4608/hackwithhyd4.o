# The human half — step by step

Everything in `docs/content/` is drafted. This file is the part no agent can do for you.

**Total time:** about 2.5 hours for two people, most of it in parallel. The video is the only
part that needs you both in the same room (or on the same call).

**Hard dependency order.** Three things are sequential and nothing else is:

```
screenshots ──> edit article ──> PUBLISH article ──> get URL ──> LinkedIn post ──> Reddit link post
                                                                       |
video (independent, can run any time) ──> thumbnail ──> YouTube ───────┘
```

You cannot write the LinkedIn post before the article is live, because the first comment is the
article URL. Everything else can happen in any order.

---

## Phase 0 — Fifteen minutes of setup, both of you together

### 0.1 Split the articles

Open [TITLES.md](TITLES.md). Two drafts exist:

| Draft | Angle | Code it quotes | Best for |
|---|---|---|---|
| [article-A-memory-design.md](article-A-memory-design.md) | Memory design: why recall is not a counter, the scoreboard split, the Notebook | `memory/gateway.py`, `engine/learner.py`, `engine/levels.py` | whoever worked on memory, replay, or the dashboard |
| [article-B-llm-boundary.md](article-B-llm-boundary.md) | The LLM boundary: one enum, deterministic safety, no attacker text in prompts | `llm/intent.py`, `safety/rules.py` | whoever worked on intent, safety, or the phone |

Pick one each. **Do not both publish the same one** — the contest wants one article per member,
and two near-identical posts look worse than two different ones.

If there are more than two of you, tell me and I will write a third and fourth angle from the
remaining titles (the scrubber, the fallback ladders, the no-text interface, and the replay
harness are all strong and completely untouched by A and B).

### 0.2 Repo visibility and secrets — DONE, nothing for you here

Checked on 19 Dec:

- `https://github.com/Charvitha4608/hackwithhyd4.o` returns HTTP 200 unauthenticated, and the
  GitHub API reports `visibility: public`. Every link in the articles will resolve.
- `.env` was never committed. The only `gsk_`-shaped strings in history are fake keys inside
  test files. Both `.env` and `.env.bak-213324` are covered by `.gitignore` (`.env.*`), and
  there are no untracked files, so `git add .` cannot catch them.

Nothing to do. If you ever want to re-check it yourself:

```powershell
git log --all --name-only --format="" | Sort-Object -Unique | Select-String "\.env$"
```

### 0.3 Wake the services

Render's free tier sleeps after 15 minutes idle and takes about a minute to wake.

```powershell
uv run --project backend python scripts/warmup.py
```

Then open https://hackwithhyd4-o.onrender.com/api/health and https://hackwithhyd4-o.vercel.app
and check both answer. Do this again right before you record.

### 0.4 Decide about Hindsight credits — this one is a judgement call

`docs/DECISIONS.md` (19 Dec) records that Hindsight Cloud writes return **HTTP 402, out of
prepaid credits**. Reads work fine. The consequence: `data/notebook/` currently holds scoreboard
*templates*, not mental models that Hindsight actually wrote.

- **It does not affect the articles.** They describe the completed system, which the brief
  explicitly asks for, and the credit failure is written up honestly as a failure mode.
- **It does affect the video.** The Notebook beat (2:40) is far stronger showing real Hindsight
  prose citing dated observations than a template.

If you top up:

```powershell
uv run --project backend python scripts/replay_simulator.py --build-banks --elder all --days 21
uv run --project backend python scripts/replay_simulator.py --dry-run
```

**Run the second command.** `--build-banks` overwrites `data/notebook/` and will break
`test_golden_demo` and `test_replay` until you regenerate. The build is idempotent
(`document_id = session-<id>`), so if it dies halfway, just run it again — nothing to repair.

If you do not top up: record the video anyway, and when you reach the Notebook say "built from
the skill scoreboard" instead of "written by Hindsight". Do not claim the stronger thing. The
caption on screen already says which one it is.

---

## Phase 1 — Screenshots, 20 minutes, one person does all five

Both articles reference these by exact filename. Save them into `docs/content/images/` with
**exactly** these names and the markdown picks them up with no edits.

```powershell
cd backend; uv run uvicorn app.main:app --reload --port 8000
# second terminal
cd frontend; npm run dev
```

Windows capture: **Win + Shift + S**, drag, then paste into Paint and save as PNG, or let the
Snipping Tool notification save it for you.

| # | File | Click path | What must be in frame |
|---|---|---|---|
| 1 | `01-phone-guidance.png` | `localhost:5173/#/demo?director=1` → Reset → Day 1 → say or type "video call chinna" → tick the photo | The phone with the **glowing spotlight and the finger** on one button, plus Sahay's dock. Catch it mid-step, before the tap. |
| 2 | `02-why-chip.png` | Director → Reset → Day 12 → tap through to the warning → **click the "Why?" chip** | The chip expanded, showing "seen 5 times" and a date. This is the single most important image in the pack. |
| 3 | `03-stop-screen.png` | Director → **Trigger scam SMS** → open the thread | The red STOP screen **and** the judge column showing the rule chips next to the own-memory chip |
| 4 | `04-notebook.png` | `localhost:5173/#/dashboard` → Notebook → drag the slider from Day 1 to Day 12 | Both days visible with the changed lines highlighted |
| 5 | `05-tests.png` | `cd backend; uv run pytest -q` | The line `844 passed`. **Raise the terminal font to 18pt first** (Windows Terminal: Ctrl + `+`). |

Optional and worth having: `06-memory-panel.png` (the judge Memory panel showing recalled and
retained lines with `hindsight_calls`), and `07-team.jpg` (a webcam shot of the two of you — the
brief says it adds personality, and it does).

**Crop tight.** No taskbar, no browser tab titles, no bookmarks bar, nothing with a real name or
email address in it. Check every image for that before you move on.

---

## Phase 2 — Edit your article, 30 minutes, separately

The drafts are credible but they are in my voice, not yours. The brief is blunt about this and
it is right: the best articles sound like a person wrote them.

**Change these:**

1. **The first paragraph.** Readers decide there. Rewrite it as the thing *you* actually remember
   about building this — the moment something worked, or the moment you realised the design was
   wrong. One concrete memory beats any hook I can invent.
2. **Add one thing only you know.** A bug that took an afternoon. A thing you argued about. A
   thing you cut. Three sentences is enough and it is the most convincing part of the piece.
3. **Pronouns.** Both drafts use "I". If you want to credit your teammate, "we" is fine — just be
   consistent within one article.
4. **Anything you disagree with.** I made opinionated claims. If you would not say it out loud,
   delete it.

**Do not change these:**

- The three Hindsight links. They are a submission requirement:
  `https://github.com/vectorize-io/hindsight`, `https://hindsight.vectorize.io/`,
  `https://vectorize.io/what-is-agent-memory`.
- The code snippets. They are copied verbatim from the repo. If you edit one, it stops matching
  the code, and the one reader who checks is the one you most want to impress.
- The word "simulated" wherever it appears next to a number. Those numbers come from a replay
  harness with fake services, and saying so is what makes the rest of the article believable.

**Two words must never appear:** the name of the event, and the banned product word from
AGENTS.md §1. Check before you publish:

```powershell
Select-String -Path docs\content\article-*.md,docs\content\linkedin-*.md,docs\content\video-script.md -Pattern "hackathon|tutor"
```

That must print nothing. (It deliberately skips this file and the pack README, which both
name those words in order to warn you about them.)

---

## Phase 3 — Publish the article, 15 minutes each

### Which platform

**Pick Dev.to** unless you have a reason not to. It takes markdown directly, renders fenced code
blocks with syntax highlighting, and is where the audience for this piece already is.

Medium is the other common choice, but it does **not** accept pasted markdown — headings become
plain text and code blocks lose their formatting. If you use Medium, you will be reformatting by
hand for twenty minutes, and code has to go in as a GitHub Gist embed.

Hashnode and Substack both take markdown and are fine. LinkedIn **Articles** are allowed too, and
are different from a LinkedIn **post** — you need both, they are not interchangeable.

### Dev.to, step by step

1. Sign in at https://dev.to (GitHub login works).
2. **Create Post** → top right, click **⚙ (Markdown editor)** if you are not already in it.
3. Paste the whole of `publish-ready/devto-A-memory-design.md` or
   `publish-ready/devto-B-llm-boundary.md`. Those two already carry Dev.to front matter (title,
   `published: false`, tags), so the title and tag fields fill themselves. Edit your voice into
   that copy, not the original.
4. Images: the paste-ready files use loud placeholders — `PASTE_IMAGE_URL_1` through `_6` —
   instead of local paths, so a missed one is impossible to overlook. The HTML comments at the
   top of the file say which screenshot each number is. For each: drag the PNG into the editor
   body, Dev.to uploads it and gives you a `https://media.dev.to/...` URL, then replace the
   placeholder with it. Keep the italic caption line underneath.
   **Or:** upload all six, send me the URLs, and I will hand you a finished file with no
   placeholders left.
5. Tags are already in the front matter: `ai`, `agents`, `python`, `memory`.
6. Add a cover image — reuse `01-phone-guidance.png` or the architecture diagram.
7. **Preview**. Check every code block rendered as a block and not as paragraph text. Check all
   three Hindsight links are clickable.
8. **Publish**. Copy the URL.

### After publishing — both of you

Paste your two live URLs into `README.md` where it currently says *"Articles and posts: add each
member's links"*. Tell me the URLs and I will do that, fill them into both LinkedIn drafts, and
commit.

---

## Phase 4 — Reddit, 5 minutes each

The brief requires a **Link post**, not a text post, to one of:
r/llmdevs · r/sideproject · r/aiagents · r/aimemory

1. Open the subreddit → **Create Post** → select the **Link** tab (not Text).
2. Title: your article title, unchanged.
3. Link URL: your article URL.
4. Post.

Two of you, so use two different subreddits — r/llmdevs for the LLM-boundary article,
r/sideproject for the memory-design one, is a sensible split.

**Gotcha:** some of these subreddits auto-remove posts from accounts with low karma or less than
a few days of age. After posting, open your own post in an incognito window. If it is not there,
it was filtered — message the moderators, or post to r/sideproject instead, which is the most
permissive of the four.

---

## Phase 5 — LinkedIn, 10 minutes each, only after the article is live

Your draft is [linkedin-A-memory-design.md](linkedin-A-memory-design.md) or
[linkedin-B-llm-boundary.md](linkedin-B-llm-boundary.md). Both are already under the 800-character
limit. **Do not add the article URL to the post body** — links in the body suppress reach, which
is exactly why the brief puts it in the first comment.

1. The repo URL is already filled in — both posts are final text, 790 and 793 characters.
2. LinkedIn strips markdown. Paste as plain text and check the line breaks survived — the post is
   written in short paragraphs on purpose, because most people read it on a phone.
3. Attach one image: `02-why-chip.png` or the architecture diagram. Posts with an image do
   measurably better and the Why chip is the most legible single screenshot you have.
4. Tag **Code.in** — type `@Code.in` and pick it from the dropdown so it becomes a real mention
   and not plain text.
5. Post.
6. **Immediately** add comment 1: `Full write-up: <your article URL>`
7. Then add comment 2: `Here's Hindsight if you want to check it out: https://github.com/vectorize-io/hindsight`

Both comments are required by the brief. Post them within a minute of the post going up.

**Never in the post, the comments, or the hashtags:** the name of the event. Hashtags are
`#AIAgents #AgentMemory #Hindsight #AIMemory #LLM` and nothing else — no student or event tags.

---

## Phase 6 — The video, 45–60 minutes, both of you, one per team

Running order, on-screen cues and the exact narration are in
[video-script.md](video-script.md). **Do not read it aloud.** Read it twice, then talk.

### Setup, 10 minutes

```powershell
uv run --project backend python scripts/warmup.py   # wake Render
cd backend; uv run pytest -q                        # should print 844 passed
cd frontend; npm run dev
```

Open and arrange before you hit record:
- Tab 1: `localhost:5173/#/demo?director=1`
- Tab 2: `localhost:5173/#/dashboard`
- Editor on `backend/app/memory/gateway.py`, scrolled to the docstring
- A terminal, font at 18pt

Then: close Slack, WhatsApp, Teams and Outlook. Turn on Windows **Focus assist**. Close every
browser tab that is not one of the two above — your tab titles are on camera. Hide your
bookmarks bar (Ctrl+Shift+B).

### OBS settings

Free, from https://obsproject.com.

- Settings → Video → Base **1920x1080**, Output **1920x1080**, **30 fps**
- Settings → Output → Recording format **mp4**, quality "High"
- Sources → **Display Capture** (or Window Capture if you have two monitors and only want one)
- Sources → **Audio Input Capture** for your mic. Speak normally and watch the meter: it should
  sit in the **yellow**, never touching red.
- Optional and preferred by the brief: Sources → **Video Capture Device** for your webcam, sized
  small in a bottom corner.

Record a 20-second test first and **play it back**. Bad audio is the one mistake you cannot fix
in editing, and it is always discovered after the good take.

### Recording

- Rehearse once without recording. You will find the one click that does not work the way you
  remembered.
- Target 3 minutes. The limit is 5. Shorter is better and the brief says so.
- **If you fumble, keep going.** Do not restart. The brief explicitly prefers authentic over
  polished, and a restart usually produces a worse, stiffer take.
- Say your name in the first ten seconds.
- If a service is down mid-take, say so out loud and point at the status bar — it names which
  fallback rung is live. That is a feature, and showing it is better than pretending.
  `SAHAY_FAKE_ALL=1` runs everything offline if you need a guaranteed clean take.

### Thumbnail

Open https://gemini.google.com (any free Google account), select **Create image**, upload a photo
of one or both of you, and paste the prompt from [thumbnail-prompt.md](thumbnail-prompt.md).
Generate two or three and pick one.

Image models mangle lettering. If the text comes out garbled, regenerate with **no text at all**
and add the headline yourself in Canva or PowerPoint: heavy sans-serif, white fill, thick dark
outline, top third of the frame.

### YouTube upload

1. https://studio.youtube.com → **Create** → **Upload videos**.
2. Title: pick one of the five in [video-script.md](video-script.md).
3. Description: paste the description block from the same file. The repo URL is already in it,
   along with the three Hindsight links and chapter timestamps.
4. **Visibility: Public.** Not unlisted. The brief requires a public video and will not accept a
   Drive link.
5. **Custom thumbnail needs a verified account.** If the thumbnail upload button is greyed out,
   go to https://youtube.com/verify and verify by phone. It takes two minutes but it is instant
   only if you do it *before* you need it — do this during Phase 0, not while uploading.
6. Paste the video URL into `README.md` where it says *"Demo video: add the link"*.

---

## Phase 7 — Close it out, 10 minutes

- [ ] Both article URLs in `README.md`
- [ ] Video URL in `README.md`
- [ ] Both LinkedIn post URLs noted somewhere (you will need them for the submission form)
- [ ] `Select-String -Path docs\content\article-*.md,docs\content\linkedin-*.md,docs\content\video-script.md -Pattern "hackathon|tutor"` prints nothing
- [ ] `uv run pytest -q` still prints 844 passed
- [ ] Commit and push, so the public repo matches what the articles describe

Tell me when the URLs exist and I will fill them in, update the README, re-run the suite and
commit in one pass.

---

## The five things most likely to go wrong

1. ~~The repo is still private.~~ Checked: it is public, and no key is in history.
2. **Medium eats the code blocks.** Use Dev.to, or budget twenty minutes and Gist embeds.
3. **The YouTube thumbnail button is greyed out** because the account is not phone-verified.
   Verify during Phase 0.
4. **The Reddit post is silently auto-removed** by a karma filter. Always check in incognito
   afterwards.
5. **Render was asleep** when you started recording, so the first API call in the video hangs for
   a minute. Run `warmup.py` immediately before you hit record, not an hour before.
