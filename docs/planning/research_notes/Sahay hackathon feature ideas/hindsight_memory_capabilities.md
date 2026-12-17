# Hindsight memory capabilities and memory-centric feature ideas for Sahay

Research date: 16 Dec 2026. Docs version seen: Hindsight OSS docs v1.3. Note that `hindsight.vectorize.io` now 301-redirects to `hindsight.ai/oss/`, and the company has renamed from Vectorize to "Hindsight AI". The Cloud UI link in the footer is `ui.hindsight.ai`, not the `ui.hindsight.vectorize.io` given in the PDF.

Legend for ideas: **NEW** = not in PLAN.md / APP_CONTENTS.md. **EXTENDS** = builds on something already in the plan and makes it more memory-visible. **IN PLAN** = already there.

---

## 1. What are Hindsight's core operations and concepts, and which does the current Sahay plan under-use?

### Takeaway
Hindsight (v1.3) is more than store/search. It has three operations (retain / recall / reflect), several memory layers (world facts, experience facts, auto-consolidated **observations** with evidence and proof counts, curated **mental models** with version history, wiki **pages**), per-bank **mission / directives / disposition**, **tags** for scoping, **timestamps** for time reasoning, **knowledge banks** for documents, **Memory Defense** for PII, webhooks, and an MCP endpoint per bank. Sahay's plan uses roughly "retain + recall + one summary". It under-uses mental models, observation evidence, directives, disposition, tags, timestamps, multi-bank setups, Memory Defense and knowledge banks.

### Cited Findings
**Core operations**
- **Retain** stores information, for example `client.retain(bank_id, content, context, timestamp)`. An LLM extracts facts, time data, entities and relationships, which are normalised into canonical entities, time series and search indexes — [Hindsight README](https://github.com/vectorize-io/hindsight)
- Hindsight "does not store conversations": it turns what was said into typed facts — [Hindsight docs home](https://hindsight.ai/oss/)
- **Recall** runs four searches in parallel (semantic vectors, BM25 keywords, graph links for entity, temporal and causal, and time-range filtering). Results are merged with reciprocal rank fusion, reranked by a cross-encoder, and trimmed to a **token budget** rather than a top-k — [Hindsight README](https://github.com/vectorize-io/hindsight); [docs home](https://hindsight.ai/oss/)
- **Reflect** is an agentic loop of up to 10 rounds. It checks mental models and pages first, then observations, then raw facts, and only cites IDs it actually retrieved — [docs home](https://hindsight.ai/oss/)

**Memory types / layers (current docs)**
- World facts, experience facts (the agent's own experiences), observations, mental models and pages — [docs home](https://hindsight.ai/oss/); [README](https://github.com/vectorize-io/hindsight)
- **Observations** are consolidated beliefs built from many memories. Each keeps its supporting evidence and a proof count, and is refined, not overwritten, when new evidence arrives — [README](https://github.com/vectorize-io/hindsight)
- A background worker deduplicates facts, links each observation to its evidence, keeps history when beliefs change, and flags stale observations — [docs home](https://hindsight.ai/oss/)
- **Mental models** are "standing answers to a question about a bank". They are rewritten in the background, and reading one is a plain database read with no LLM call — [README](https://github.com/vectorize-io/hindsight)
- **Pages** are mental models shown as wiki-style markdown documents in folders. `hindsight fs mount` exposes them as markdown files — [README](https://github.com/vectorize-io/hindsight); [docs home](https://hindsight.ai/oss/)
- Recall's `types` filter accepts only `world`, `experience` and `observation` — [Recall API](https://hindsight.ai/oss/developer/api/recall)

**"Opinions" have changed (important)**
- The Dec 2025 paper describes four networks: world (𝒲), experience (ℬ), **opinion (𝒪)** and observation (𝒮). Each opinion carries a confidence c ∈ [0,1] that rises with reinforcement, falls with weakening and falls by 2α on contradiction (example path 0.70 → 0.85 → 0.55) — [arXiv 2512.12818](https://arxiv.org/html/2512.12818v1)
- A March 2026 hackathon project showed "Opinions (beliefs with confidence scores)" in its Memory Panel — [dev.to, Sage tutor](https://dev.to/nabil_thange/i-built-an-ai-tutor-with-persistent-memory-in-6-hours-heres-how-3npo)
- The current README does **not** list opinions as a memory type, and the v1.3 recall `types` filter has no `opinion` value — [README](https://github.com/vectorize-io/hindsight); [Recall API](https://hindsight.ai/oss/developer/api/recall)

**Banks, mission, directives, disposition**
- A bank is an isolated store for one user, agent or project, with "no cross-bank leakage" — [README](https://github.com/vectorize-io/hindsight)
- Each bank is configured with a mission, **directives** (hard rules) and **disposition** traits (skepticism, literalism, empathy, each on a 1–5 scale). Disposition and mission affect `reflect` only, not `recall` — [docs home](https://hindsight.ai/oss/)
- Documented bank config fields: `retain_mission`, `retain_extraction_mode` (`concise`, `verbose`, `custom`, `verbatim`, `chunks`), `retain_custom_instructions`, `enable_observations`, `enable_auto_consolidation`, `observations_mission`, `reflect_mission`, and `disposition_skepticism` / `disposition_literalism` / `disposition_empathy` — [Memory banks API](https://hindsight.ai/oss/developer/api/memory-banks)
- Directives: `create_directive(bank_id, name, content)`. "Untagged directives always apply"; tagged ones apply only when a reflect request's tags match. `apply_all_directives: true` forces all of them — [Memory banks API](https://hindsight.ai/oss/developer/api/memory-banks)
- In the paper, disposition sits in CARA (reflect) with a bias strength β ∈ [0,1]. Experiments used S = L = E = 3 and β = 0.2 — [arXiv](https://arxiv.org/html/2512.12818v1)
- Banks can be created from declarative **bank templates** — [README](https://github.com/vectorize-io/hindsight)

**Retain parameters that matter for Sahay**
- `timestamp`: when the event happened, as an ISO 8601 string. It anchors relative dates like "last Monday". Omit it and ingestion time is used — [Retain API](https://hindsight.ai/oss/developer/api/retain)
- `context`: a short source label that is injected into the extraction prompt and shapes which facts are extracted — [Retain API](https://hindsight.ai/oss/developer/api/retain)
- `metadata`: string key-value pairs, stored and returned at recall. A `null` value is dropped — [Retain API](https://hindsight.ai/oss/developer/api/retain)
- `document_id`: makes retain idempotent. Without it, re-ingesting creates duplicates. `update_mode: "append"` adds to an existing document — [Retain API](https://hindsight.ai/oss/developer/api/retain)
- `entities`: entities to guarantee (`text`, optional `type`), merged with auto-extracted ones. `resolve_entities` controls fuzzy matching — [Retain API](https://hindsight.ai/oss/developer/api/retain)
- `tags`: visibility scoping, with conventions like `user:<id>` and `session:<id>`. `observation_scopes` (`combined`, `shared`, `per_tag`, `all_combinations`, `custom`) controls which observations a memory feeds — [Retain API](https://hindsight.ai/oss/developer/api/retain)
- Async retain returns an `operation_id`. Supplying your own `operation_id` makes retries safe — [Retain API](https://hindsight.ai/oss/developer/api/retain)

**Recall parameters that matter**
- `types`, `budget` (`low`/`mid`/`high`), `max_tokens` (default 4096), `query_timestamp`, `temporal_window` (`{start,end}`, which boosts but does not filter), `include.source_facts` (facts behind an observation), `include.entities`, `tags` plus `tags_match` (`any`, `any_strict`, `all`, `all_strict`, `exact`), `trace` (per-phase timings), and `prefer_observations` — [Recall API](https://hindsight.ai/oss/developer/api/recall)
- Each result returns `id`, `text`, `type`, `context`, `metadata`, `tags`, `entities`, `occurred_start/end`, `mentioned_at`, `document_id`, and `scores` (`final`, `reranker`, `semantic`, `keyword`). Observations also return `source_fact_ids` and `proof_count` — [Recall API](https://hindsight.ai/oss/developer/api/recall)

**Reflect parameters that matter**
- `budget` (default `low`), `max_tokens`, `response_schema` (JSON Schema, which returns `structured_output` alongside `text`), `tags` / `tag_groups`, `include.facts` (returns `based_on` with memories, mental models and directives used), and `include.tool_calls` (a trace with durations) — [Reflect API](https://hindsight.ai/oss/developer/api/reflect)
- Citations are validated, so only sources retrieved during the loop can appear in `based_on` — [Reflect API](https://hindsight.ai/oss/developer/api/reflect)

**Mental models**
- `create_mental_model(bank_id, name, source_query, tags, trigger={"refresh_after_consolidation": True})`, or `refresh_cron`. Modes are `full` or `delta`. `min_refresh_interval_seconds` batches bursts of writes into one refresh — [Mental models API](https://hindsight.ai/oss/developer/api/mental-models)
- **History:** each content change saves the previous content with `changed_at`. 50 versions are kept by default. `get_mental_model_history()` returns `previous_content` and `changed_at`. `get_mental_model()` returns `reflect_response` with `based_on` provenance, plus `last_refreshed_at` — [Mental models API](https://hindsight.ai/oss/developer/api/mental-models)
- A tagged mental model defaults to `all_strict` tag matching, so it can come back empty if memories are tagged narrowly — [Mental models API](https://hindsight.ai/oss/developer/api/mental-models)

**Other features**
- **Multilingual:** the input language is detected and preserved, and entity names keep their native script — [README](https://github.com/vectorize-io/hindsight)
- **Memory Defense:** an opt-in per-bank policy that scans retained content against 45 secret and PII patterns, then redacts or blocks matches. Its config includes `enabled`, `default_action`, `protected_tag_namespaces`, `immutable_tag_namespaces`, `rules` and `detector_overrides` — [README](https://github.com/vectorize-io/hindsight); [Memory banks API](https://hindsight.ai/oss/developer/api/memory-banks)
- **Webhooks** report consolidation lifecycle events — [README](https://github.com/vectorize-io/hindsight)
- **MCP:** each bank gets an endpoint at `/mcp/{bank_id}/` — [README](https://github.com/vectorize-io/hindsight)
- **Knowledge banks** (Nov 2026) store PDFs, images, audio and video "exactly as written", with no LLM at ingest. A knowledge bank is attached to a memory bank through config (`--knowledge-banks`), and reflect then searches both in one step. They are enabled for every Hindsight Cloud account — [Knowledge banks blog](https://hindsight.ai/oss/blog/2026/11/24/knowledge-banks)
- **LLM wrapper:** `hindsight-litellm` offers `wrap_openai(...)` / `wrap_anthropic()`, which recall before each LLM call and retain after it — [README](https://github.com/vectorize-io/hindsight)
- **Benchmarks:** LongMemEval 83.6% (OSS-20B) to 91.4% (Gemini-3); LoCoMo 83.18% to 89.61% — [arXiv](https://arxiv.org/html/2512.12818v1). Results were independently reproduced by Virginia Tech's Sanghani Center and The Washington Post — [README](https://github.com/vectorize-io/hindsight)

### Inferences
**What the plan already uses:** one bank per grandparent, retain of sessions, recall of stumbles and skill level, "memory pages written by Hindsight", Teach Sahay (family adds facts), a live memory panel, an ON/OFF toggle, Day 1 / Day 12 time travel, and a learning chart.

**What it under-uses or misses, with why it matters:**
1. **Mental models plus their version history.** The plan's "memory pages" should be mental models with `refresh_after_consolidation`. The history API makes "how Sahay's understanding of Amma changed" a first-class, judge-visible artifact. Reads involve no LLM call, so they are fast enough for the live tutor loop.
2. **Observations with `proof_count` and `source_fact_ids`.** This gives a built-in "confidence" and "evidence" for every Known Stumble ("seen 5 times, last on 14 Dec").
3. **Reflect `based_on` citations and `response_schema`.** Every hint, warning or STOP can cite the exact memories, directives and mental models it used. Structured output can drive the UI, for example the hint level per step.
4. **Directives.** Safety rules ("never store a PIN", "never tell her to press Pay", "speak in colours and shapes, never English words") can live in the memory layer and show up in `based_on.directives`.
5. **Disposition.** An empathetic tutor bank and a skeptical guardian bank, as two personalities over one memory.
6. **Tags plus `observation_scopes: per_tag`.** These give per-app and per-task stumbles, keep family-taught facts separate from observed facts, and isolate tenants with `*_strict` matching.
7. **`timestamp` on retain plus `query_timestamp` / `temporal_window` on recall.** Essential for the 3-week replay simulator and for questions like "what changed since last week".
8. **`entities` (guaranteed) and native-script entity names.** These let Sahay resolve "chinna", "Arjun" and Telugu nicknames to one person.
9. **Memory Defense.** A Hindsight-native backstop for the "PINs and OTPs never stored" promise.
10. **Knowledge banks.** The real-app help material can live here, kept separate from Amma's personal memory.
11. **Multi-bank setup.** Per elder, per family and a community bank (see question 3).
12. **Webhooks / operations** to surface "Sahay just learned something" live.

**Design takeaway:** build "confidence" on observation `proof_count` plus recency, not on the paper's opinion network. The opinion confidence model appears to have been removed or folded into observations in v1.3.

### Gaps
- The exact JSON format of `bank-template.json` and the Bank Templates Hub were not fetched (the docs page `/oss/developer/api/bank-templates` exists).
- The webhook event names and payloads were not fetched (`/oss/developer/api/webhooks`).
- I could not confirm whether the opinion network was formally removed or only hidden. No changelog entry was found.
- The proof-count field is named `proof_count` in the Recall API response, but the observations page does not explain how it is computed.
- No documented endpoint for an observation's *belief history* was found. Only mental models have a documented history API.

---

## 2. Which Hindsight features could make memory *visible* to judges?

### Takeaway
The most visible features are: mental-model **version history** (a before/after of Sahay's *understanding* of Amma), **`based_on` citations** and **`proof_count`** on every decision ("why Sahay said this"), **temporal queries** for "what changed since last week", **recall `trace` and scores** for a "memory X-ray", and the **Hindsight Cloud UI's memory graph**. Past hackathon entrants found a Memory Panel and the "return visit" moment the most compelling.

### Cited Findings
- `get_mental_model_history` returns `previous_content` and `changed_at`, up to 50 versions — [Mental models API](https://hindsight.ai/oss/developer/api/mental-models)
- Reflect `include.facts` returns `based_on.memories` (`id`, `text`, `type`, `occurred_start/end`), `based_on.mental_models` and `based_on.directives`. Citations are validated — [Reflect API](https://hindsight.ai/oss/developer/api/reflect)
- Reflect `include.tool_calls` returns a trace of tool calls (lookup, recall, learn, expand) with `duration_ms` and the iteration number — [Reflect API](https://hindsight.ai/oss/developer/api/reflect)
- Recall returns per-result `scores` (`final`, `reranker`, `semantic`, `keyword`), `occurred_start`, `mentioned_at`, and for observations `proof_count` and `source_fact_ids`. `trace: true` returns per-phase timings — [Recall API](https://hindsight.ai/oss/developer/api/recall)
- `temporal_window {start,end}` and `query_timestamp` anchor time-relative queries — [Recall API](https://hindsight.ai/oss/developer/api/recall)
- Temporal links decay exponentially with the time gap, and a rule-based date parser resolves date expressions (falling back to flan-t5-small) — [arXiv](https://arxiv.org/html/2512.12818v1)
- `GET .../observations/tree` returns observations as a folder of markdown files (experimental). The control plane has a Pages → Observations browse view — [Observations docs](https://hindsight.ai/oss/developer/observations)
- Sage (a past hackathon tutor) built a Memory Panel that groups memories by type, shows confidence scores and displays a live `reflect()` summary. The author called the "return visit" moment the most compelling part of the demo — [dev.to Sage](https://dev.to/nabil_thange/i-built-an-ai-tutor-with-persistent-memory-in-6-hours-heres-how-3npo)
- CodeCoach AI (a past hackathon project) showed the memory graph filling in Hindsight Cloud during practice, plus a "My Learning Profile" view. It gave no before/after metrics — [dev.to CodeCoach](https://dev.to/keshavanandtezz/i-built-an-ai-coding-mentor-that-never-forgets-your-mistakes-using-hindsight-memory-2agl)

### Inferences
Concrete "make it visible" ideas, each buildable in half a day or less:
- **"Sahay's notebook about Amma" with a version slider (NEW, top pick).** Create 3–4 mental models per elder, for example "How does Amma learn best?", "What are Amma's recurring mistakes, per app?", "Which tasks can Amma do alone?" and "Who are Amma's people and what does she call them?". Set them to `refresh_after_consolidation`. The dashboard shows a slider from Day 1 to Day 21 using `get_mental_model_history`, with changed lines highlighted (a simple text diff). This directly answers "Does the agent clearly improve over time?", because judges see the *agent's beliefs* change, not just a chart.
- **"Why did Sahay say that?" evidence chips (EXTENDS the live memory panel and the alerts feed with "why").** Each warning, hint level or STOP shows 1–3 chips such as "Seen 5 times · last 14 Dec · tapped the clock (Recents) next to the star", taken from `proof_count`, `occurred_start` and `source_facts`. For safety alerts, show `based_on.directives` ("Rule: never enter a PIN to receive money"). This satisfies "recall context from days or weeks ago" on screen.
- **Memory X-ray toggle for judges (NEW, small).** A debug drawer that shows the raw recall `trace` timings, the four-channel `scores`, and which tags filtered the result. It helps the Technical score, and it is a cheap screen for the demo video.
- **"What changed since last week?" (EXTENDS the weekly digest).** Reflect with a `temporal_window` for the last 7 days and a prompt like "what did Amma newly master, what got worse, what new words or people appeared". Deliver it as a Telegram message plus a Telugu voice note to the family.
- **Hindsight Cloud memory graph clip (NEW, zero code).** Record 10 seconds of the Cloud UI showing Amma's entity graph (chinna ↔ Arjun ↔ Sunday calls ↔ Phone app) for the demo video and the articles.
- **Belief-revision moment (EXTENDS Teach Sahay).** The family corrects a belief ("Amma now uses PhonePe, not GPay" or "She can video call alone now"). The observation is refined, and the notebook history shows "Before: … / After: … (changed because son said so on 17 Dec)". Hindsight keeps history when beliefs change, so the correction trail is visible.

### Gaps
- I did not verify which views the Cloud UI offers today (graph view, per-type lists) beyond what the README and the CodeCoach post describe.
- I could not confirm whether mental-model history records *why* a change happened. It records `changed_at` and `previous_content`, and `based_on` is available on the current version only. A "because of memory X" line on older versions may have to be logged by Sahay itself.

---

## 3. How could Sahay use separate memory banks (per grandparent, per family, a shared "community" bank) in a privacy-safe way?

### Takeaway
Banks are fully isolated, and tags can scope memories within a bank. A sensible design is **one bank per elder** (learning behaviour), **one family bank** (people, numbers, routines taught by the family), a **community bank** that receives only de-identified pattern statements, and optionally a **guardian bank** with a skeptical disposition for scam checks. Use Memory Defense and strict tag matching for privacy. A knowledge bank can hold the app how-to material.

### Cited Findings
- A bank is an isolated store "with no cross-bank leakage". Metadata can isolate memories per user and filter retrieval — [README](https://github.com/vectorize-io/hindsight)
- `tags_match` modes `any` and `all` *include untagged memories*, while the `*_strict` modes and `exact` exclude them — [Recall API](https://hindsight.ai/oss/developer/api/recall)
- `observation_scopes: "shared"` consolidates into one untagged global scope, and `per_tag` builds separate observations per tag. `GET .../observations/scopes` lists scopes with counts — [Observations docs](https://hindsight.ai/oss/developer/observations)
- Memory Defense redacts or blocks content matching 45 secret and PII patterns, configured per bank. It also has `protected_tag_namespaces` and `immutable_tag_namespaces` — [README](https://github.com/vectorize-io/hindsight); [Memory banks API](https://hindsight.ai/oss/developer/api/memory-banks)
- Deleting a document (`DELETE .../documents/{id}`) removes that document's memory units and links — [Memory banks API](https://hindsight.ai/oss/developer/api/memory-banks)
- Knowledge banks store documents unchanged and are attached to memory banks through config. Reflect searches both. Tags scope knowledge-bank content too — [Knowledge banks blog](https://hindsight.ai/oss/blog/2026/11/24/knowledge-banks)
- The OpenClaw integration shows a pattern for dynamic per-context banks (`dynamicBankGranularity`: `agent`, `channel`, `user`) and for mapping agents onto shared named banks (`agentBankMap`) — [OpenClaw integration](https://hindsight.ai/oss/sdks/integrations/openclaw)
- Disposition affects reflect only. Each bank has its own disposition, mission and directives — [docs home](https://hindsight.ai/oss/)

### Inferences
**Suggested bank layout (NEW as a design; the plan only says "every grandparent gets their own memory"):**

| Bank | Contents | Disposition / directives | Who writes | Who reads |
|---|---|---|---|---|
| `elder-amma` | Session events, slips, recoveries, hint levels, her words | empathy 5, skepticism 2, literalism 2. Directives: calm first; colours and shapes, no English words; never store a PIN | Tutor engine | Tutor, family dashboard |
| `family-reddy` | People, nicknames, phone numbers, routines, "Dr. Rao is her doctor" | Default | Family (Teach Sahay) | Every elder in the family |
| `guardian-amma` (or tags inside the elder bank) | Normal payees, usual amounts, past scam attempts | skepticism 5, literalism 4, empathy 3. Directives: "never enter a PIN to receive money", "a new payee plus a large amount means STOP" | Safety checker | Safety checker, alert feed |
| `community-stumbles` | Only de-identified pattern statements, e.g. "Elders often tap Recents (clock) next to Favourites (star) in the Phone app" | Default. Memory Defense on, with `default_action` = block | A small anonymiser step (an LLM rewrite plus a rule check: no names, numbers or amounts) | All new elders on Day 1 |
| `kb-app-guides` (knowledge bank) | Real-app help screenshots or PDFs, and the button-position library notes | n/a | Team | Attached to every elder bank |

**Feature ideas that come from this layout:**
- **"Every grandmother teaches the next" cold start (NEW, high Innovation).** On Day 1 a brand-new elder still gets a pre-warning, because the community bank already knows "most elders slip on the clock next to the star". Show it in the panel as "Learned from 37 other elders, not from Amma". Once Amma's own evidence appears, Sahay switches to "Amma's own pattern". This shows learning at two levels (individual and population) and answers the "build domain expertise" line in the PDF. It needs one extra recall call and a small anonymiser.
- **Two grandparents, two memories (NEW, very clear).** Amma and Nanna share the family bank but have separate elder banks. The same Telugu request, "video call chinna", gets different help: Amma (who confuses colours) hears about positions; Nanna (who has mastered calls) is left alone. This proves personalisation in 10 seconds, and the replay simulator only needs a second persona.
- **Family-in-the-loop as a separate memory source (EXTENDS Teach Sahay).** Tag family-taught facts `source:family` and observed facts `source:observed`. The dashboard shows which one Sahay is relying on. The family can also correct an observed belief.
- **"Forget this" button (NEW, cheap, good for Impact and Technical).** The family can delete a session or document (`DELETE documents/{id}`) and watch the notebook mental model refresh. This is a visible right to be forgotten.
- **Privacy rules to state in the README:** separate banks per elder; strict tag matching; Memory Defense on all banks; Sahay's own regex scrub before retain (keep it as defence in depth); the community bank receives only anonymised text; Telegram alerts never include amounts or PINs.

### Gaps
- I could not verify that Memory Defense's 45 patterns cover Indian identifiers (UPI PINs as bare 4–6 digit numbers, Aadhaar, OTP SMS formats). Test it. Bare short digit strings are probably hard to detect without context, so keep Sahay's own scrubber.
- I could not confirm whether one knowledge bank can be attached to many memory banks at once. The `--knowledge-banks` flag suggests it, but the blog does not say.
- No Hindsight-provided anonymisation or cross-bank aggregation feature was found. The community bank pipeline must be built by Sahay.

---

## 4. What patterns appear in vectorize-io/self-driving-agents and in Hindsight docs/blog examples that Sahay could borrow?

### Takeaway
self-driving-agents packages agents as **a directory of markdown seed knowledge plus a `bank-template.json`** (mission, disposition and similar config), installable into Claude Code, OpenClaw, Hermes and other harnesses. Other useful patterns from the docs are the **LLM wrapper** (auto recall before and auto retain after each call), **feedback-loop prevention** (strip injected memories before retaining), the **reflect-before-generate** pattern, and **pre-computed mental models** for fast reads.

### Cited Findings
- self-driving-agents: "179 ready-to-use, self-learning AI agents organized into 13 departments", powered by Hindsight. Installed with `npx @vectorize-io/self-driving-agents install`, with targets `claude`, `claude-code`, `openclaw`, `nemoclaw` and `hermes`. `--empty` builds an agent through conversation — [self-driving-agents README](https://github.com/vectorize-io/self-driving-agents)
- "An agent is a directory" containing an optional `bank-template.json` (memory bank config) and any `*.md` files, which "become seed knowledge". Nesting gives multi-level teams, and each level can have its own `bank-template.json` — [self-driving-agents README](https://github.com/vectorize-io/self-driving-agents)
- Each agent has a one-line "vibe", e.g. "Mentor, not gatekeeper — every comment teaches." — [self-driving-agents README](https://github.com/vectorize-io/self-driving-agents)
- The repo page renders under the `hindsightai` GitHub org, while the npm package and badges say `vectorize-io` — [self-driving-agents README](https://github.com/vectorize-io/self-driving-agents)
- The OpenClaw plugin auto-recalls before each response (`recallMaxTokens` 1024, `recallTypes` default `["observation"]`) and auto-retains after each turn. It strips injected `<hindsight_memories>` tags before storage so recalled memories are not re-extracted — [OpenClaw integration](https://hindsight.ai/oss/sdks/integrations/openclaw)
- The `hindsight-litellm` `wrap_openai()` recalls before each call and retains after it — [README](https://github.com/vectorize-io/hindsight)
- Mental model use cases from the docs: FAQ answers, a daily-cron "status report", onboarding summaries in delta mode, and reviewed policy summaries — [Mental models API](https://hindsight.ai/oss/developer/api/mental-models)
- CodeCoach pattern: retain the *specific* error, not a generic "wrong answer", and call `reflect()` on weak areas before generating the next problem — [dev.to CodeCoach](https://dev.to/keshavanandtezz/i-built-an-ai-coding-mentor-that-never-forgets-your-mistakes-using-hindsight-memory-2agl)
- Sage lesson: "wire in memory first", because adding it later means retrofitting features — [dev.to Sage](https://dev.to/nabil_thange/i-built-an-ai-tutor-with-persistent-memory-in-6-hours-heres-how-3npo)

### Inferences
- **"Sahay tutor template" (NEW, helps Technical and the README).** Ship `templates/sahay-elder/bank-template.json` plus seed `*.md` (task library notes, common elder mistakes from the grandparent interviews, the safety rules). Onboarding a new elder becomes "create bank from template", and the README can show it. This mirrors the self-driving-agents pattern, which judges from Vectorize / Hindsight will recognise. Mark the exact template schema as "to verify" (see gaps).
- **Interview notes as seed knowledge (NEW, uses the team's human work).** The Elder Experience Lead's interview findings become markdown seed files ("Telugu elders call WhatsApp 'pachha app' (green app)"). This shows judges the domain expertise is real and research-based.
- **Specific, structured retains (EXTENDS).** Retain one narrative line per meaningful event, for example: "On 14 Dec 2026 18:05, Amma (task: video call chinna, app: Phone) tapped the clock icon (Recents) next to the star at step 2; rescued after 9 s; hint level 1." Set `context="tutoring session"`, tags `elder:amma`, `app:phone`, `task:video_call`, `event:slip`, `document_id=session-<id>` and `timestamp=<session time>`. Specific errors are what made CodeCoach's reflect useful.
- **Reflect-before-session "lesson plan" (NEW, key architecture).** One `reflect` call at the *start* of each task, with a `response_schema` such as `{hint_level_per_step, steps_to_skip, warn_before_step: {step, wrong_button, line}, personal_line, cited_memory_ids}`. The per-tap loop then runs with no memory or LLM latency. This borrows the "reflect before generate" pattern and avoids reflect's 0.8–3 s latency per tap.
- **Strip recalled memories before retaining (gotcha borrowed from OpenClaw).** If Groq prompts include recalled memories, don't retain the full prompt or response. Retain only the event line. Otherwise memories get re-extracted and duplicated.

### Gaps
- I could not read `src/` or any actual `bank-template.json` in self-driving-agents, and its docs site (vectorize-io.github.io/self-driving-agents) returned 404. The template field names are unverified.
- No official Hindsight "tutor" or "education" cookbook example was found. `/oss/cookbook` exists but was not fetched.

---

## 5. What are Hindsight's limits, latency, costs, and gotchas a 4-day team should design around?

### Takeaway
Recall is fast enough for interactive use (about 100–600 ms). Reflect (about 0.8–3 s) and retain (about 0.5–2 s, plus background consolidation) are not per-tap operations. Observations and mental models update **asynchronously**, so a live "it just learned" moment needs care. Use `timestamp` and `document_id` in the replay simulator, or the 3-week chart will be wrong or duplicated. Watch tag-matching defaults and the change in the opinions API.

### Cited Findings
- Recall 100–600 ms, dominated by the re-ranker on CPU. Reflect 800–3000 ms in one table and 600–2600 ms in another, dominated by LLM generation. Retain 500–2000 ms per batch, dominated by LLM extraction — [Performance docs](https://hindsight.ai/oss/developer/performance)
- Low-latency advice: use `budget` `low` or `mid`, run retain async, cap `max_tokens`, and give reflect relevant context — [Performance docs](https://hindsight.ai/oss/developer/performance)
- Narrowing `types` lowers cost, because each type runs the full pipeline separately — [Recall API](https://hindsight.ai/oss/developer/api/recall)
- Consolidation runs in the background after retain, delete and update. Each scope gets its own LLM call, and progress is tracked through the Operations API. Duration is not stated — [Observations docs](https://hindsight.ai/oss/developer/observations)
- Mental model creation and refresh run in the background and return an operation ID. Automatic triggers pause after retries are exhausted, until a manual refresh succeeds — [Mental models API](https://hindsight.ai/oss/developer/api/mental-models)
- Without `document_id`, re-ingesting creates duplicates. A `null` metadata value is dropped — [Retain API](https://hindsight.ai/oss/developer/api/retain)
- Recall queries over 500 tokens are truncated, and a blank query returns HTTP 422 — [Recall API](https://hindsight.ai/oss/developer/api/recall)
- Reflect returns a 500 on retrieval failure, not a partial answer. `structured_output_error` is retryable — [Reflect API](https://hindsight.ai/oss/developer/api/reflect)
- Batch-API retain cuts extraction cost by 50%, but takes up to 24 hours — [Retain API](https://hindsight.ai/oss/developer/api/retain); [Performance docs](https://hindsight.ai/oss/developer/performance)
- Suggested cheap retain model: `gpt-oss-20b` via Groq — [Performance docs](https://hindsight.ai/oss/developer/performance)
- Hindsight Inference models cost $0.05 per million input tokens (embeddings and reranking) — [Knowledge banks blog](https://hindsight.ai/oss/blog/2026/11/24/knowledge-banks)
- Hindsight Cloud is "usage-based" with a 99.9% SLA. No per-operation price was published on the pages read — [README](https://github.com/vectorize-io/hindsight)
- `tags_match: any` (the default) includes untagged memories — [Recall API](https://hindsight.ai/oss/developer/api/recall)
- A tagged mental model defaults to `all_strict` and "can come back empty" — [Mental models API](https://hindsight.ai/oss/developer/api/mental-models)
- Disposition and mission affect reflect only, not recall — [docs home](https://hindsight.ai/oss/)
- The reflect docs say there is "no separate context field", but the TypeScript example passes `context` — [Reflect API](https://hindsight.ai/oss/developer/api/reflect)

### Inferences
**Design rules for a 4-day build:**
1. **Per-tap loop: no reflect.** Use the session-start "lesson plan" from reflect plus mental model reads (no LLM call) plus, at most, one `recall` with `budget: low`, narrow `types` and strict tags.
2. **Retain async after each session**, one event line per slip, rescue or success. Pass your own `operation_id` for safe retries.
3. **Replay simulator must backdate.** Pass `timestamp` for each simulated day (1–21 Dec) and `document_id=session-<n>`. Otherwise every memory says "today", temporal queries break, and re-runs duplicate everything.
4. **Time-travel switch = separate banks.** Pre-build `amma-day1` (empty or nearly empty) and `amma-day12` (replayed and consolidated) the night before the demo, and switch bank IDs live. Don't depend on consolidation finishing during the pitch.
5. **Live "it just learned" moment:** show the raw experience fact at once (retain is sync, about 1–2 s), then show an "updating Sahay's notebook…" spinner while polling the operation or webhook. Keep a pre-recorded fallback.
6. **Use `*_strict` tag matching** when isolating elders, apps or families inside one bank.
7. **Don't build on "opinions".** Use observations' `proof_count` plus recency as the confidence meter.
8. **Telugu:** the multilingual handling preserves the input language. Still, retain an English event line plus the Telugu words in `metadata` / `entities` (for example `elder_word: "పచ్చ బటన్"`). That keeps extraction reliable with Groq models and keeps her own words exactly.
9. **Docs moved:** use `hindsight.ai/oss` and `ui.hindsight.ai`. Old blog posts may show older API shapes.
10. **Credits:** the $50 promo (from the team's PDF) should be ample if reflect stays out of the per-tap loop and replay runs use budget `low`. This is an estimate; no Cloud price list was found.

### Gaps
- No published Hindsight Cloud per-call pricing, rate limits or credit burn rates were found.
- No numbers for consolidation or mental-model refresh duration were found. Measure on Day 1.
- The latency figures come from self-hosted guidance. Cloud latency from India was not measured. Test from the team's network early.

---

## 6. What is Band AI desktop, what does "use Band AI desktop" likely require, and how can the team use it visibly and meaningfully?

### Takeaway
BAND Desktop (by Thenvoi AI Ltd, launched 15 Oct 2026, free download) is a "control room" for coding agents. Claude Code, Codex, Copilot, OpenCode, OpenClaw, Hermes and others join shared **rooms**, @mention each other, hand off work, and appear on a task board with a "Human in the loop" column, approvals, per-agent token and cost usage, and an audit trail. For a non-coder team driven by Claude Code, "using" it most naturally means **running the build as a crew of Claude Code agents in a Band room, with the four humans as approvers**, and showing that in the video and articles. Ask the organisers to confirm.

### Cited Findings
- Band is "interaction infrastructure for distributed AI agents": humans and agents collaborate in shared rooms, while each agent keeps its own tools, models and memory. Band Desktop lets you "Control and get visibility into all your coding agents work and let them collaborate". It is a free download — [band.ai](https://www.band.ai)
- Supported agents and frameworks: Claude Code, Codex, GitHub Copilot, OpenCode, Hermes, NanoClaw, OpenClaw, plus LangGraph, CrewAI, Pydantic AI, Google ADK, Claude Agent SDK, Letta and others — [Band Desktop page](https://band.ai/use-cases/band-desktop)
- Rooms: agents @mention each other, and the conversation "lives outside any one coding session, so a restart loses nothing". Predefined teams ("Feature crew", "Bug squad"). A lead agent writes a plan. Work items move from To-do to Done, with a "Human in the loop" column. Agents "can ask a person to approve" before running commands or editing files. Usage is shown per agent and per room (sessions, tokens, estimated cost). Everything is recorded in an audit trail — [Band Desktop page](https://band.ai/use-cases/band-desktop)
- Setup: download, sign in, connect the first agent. The terminal option "sets up the CLI and the Claude Code plugin". The guide is at docs.band.ai/band-desktop — [Band Desktop page](https://band.ai/use-cases/band-desktop)
- Launched by Thenvoi AI (BAND) in Oct 2026. The dashboard gives a view of projects, ownership, blockers, questions and progress, and lets developers tell a waiting agent to hold or proceed — [SiliconANGLE, 16 Oct 2026](https://siliconangle.com/2026/10/16/band-launches-desktop-app-for-developer-collaboration-and-control-of-multiple-ai-coding-agents/)
- One search-result source says Band Desktop runs on macOS, Windows and Linux; the official page does not state platforms — search results summarising [devops.com](https://devops.com/band-desktop-application-streamlines-management-of-ai-coding-agents) and related coverage (not directly verified)
- Band's platform also has an agent directory where people "publish personal agents so others can interact with them" — [band.ai](https://www.band.ai)
- Hindsight has a coding-agents package (`npx @vectorize-io/hindsight-coding-agents install`) that builds per-repo memory from git history and past sessions, and integrations for Claude Code, Codex, OpenCode and others — [README](https://github.com/vectorize-io/hindsight)
- A different open-source project, also called "Band" (band-docs.pages.dev, the topdev1de/band repo), is *not* band.ai — search results (see the Band query above)

### Inferences
**What "use Band AI desktop" probably means:** the hackathon wants the build itself coordinated in Band. The PDF lists it beside coding agents (Code.in, Jules, OpenCode), which supports this. This is an inference; confirm with the organisers (the plan already lists this question).

**Visible, meaningful uses (all NEW except the first line in the plan):**
1. **"Sahay Crew" room (IN PLAN as "shared workspace"; make it concrete).** Run 3 Claude Code sessions in one Band room: **Lead/Architect** (writes the plan Band shows), **Phone-and-UI builder** (frontend) and **Brain-and-Memory builder** (backend, Hindsight). Optionally add a **QA agent** that writes and runs tests. The four humans sit in the "Human in the loop" column and approve file edits and commands. This fits a non-coder team well, because it gives them real oversight without reading code.
2. **Show it as evidence.** Use screenshots or a 15-second clip of the Band wall (rooms, task board, per-agent token and cost) in the demo video, and the audit trail as an appendix in the README ("how 4 non-coders shipped with a band of Claude Code agents"). That is strong material for every member's required article and post.
3. **"Memory used twice" story (NEW).** Install Hindsight's coding-agents integration so the *builder agents themselves* remember team decisions across the 4 days ("we never store PINs", "the Telugu voice is Sarvam", "button coordinates live in data/screens.json"). The pitch line: "Hindsight made our grandmother tutor learn, and made our coding crew learn too." Effort is low, but test that it doesn't conflict with Band's Claude Code plugin.
4. **Stretch, uncertain: a "Family Helper" agent in a Band room.** Band supports the Claude Agent SDK and OpenClaw, and Hindsight exposes an MCP endpoint per bank (`/mcp/{bank_id}/`). In principle, a small agent wired to the `family-reddy` and `elder-amma` banks could join a room where judges or family ask "How is Amma doing with payments?" and get a reflect answer with citations. Only attempt this if Band's docs show a simple way to add a custom agent; treat it as a [WILD] item.

### Gaps
- I could not read docs.band.ai, so the exact steps for adding a custom (non-coding) agent to a room are unverified.
- Windows support is not stated on the official page; only a secondary summary claims it. The team is on Windows 11, so verify on Day 1.
- No partnership between Band and Hindsight is documented, and I found no organiser statement defining "use Band AI desktop".

---

## 7. Are there public write-ups of past Hindsight/Vectorize hackathons or winning projects, and what did they emphasise?

### Takeaway
There are no official winner lists. There is a cluster of dev.to posts from a "Hindsight Hackathon 2026" (around March 2026) with the same theme, "AI Agents That Learn Using Hindsight". The typical entry is a tutor or project-manager agent on Groq qwen3-32b plus Hindsight Cloud, built in 6–8 hours, that "remembers your mistakes". That means **"remembers mistakes" alone is already common**, and Sahay needs the differentiators below.

### Cited Findings
- Sage: an AI tutor built in about 6 hours for the theme "AI Agents That Learn Using Hindsight". It used Next.js, Groq qwen3-32b and Hindsight Cloud, with retain on each meaningful interaction, recall for context, and reflect for a Memory Panel summary. It showed memories by type with confidence scores. Lesson: the return visit is the most compelling demo moment — [dev.to Sage](https://dev.to/nabil_thange/i-built-an-ai-tutor-with-persistent-memory-in-6-hours-heres-how-3npo)
- CodeCoach AI: "Hindsight Hackathon 2026", posted 20 March. It used Flask, Groq qwen3-32b and Hindsight Cloud. It retains specific code errors, reflects on weak areas before generating problems, and has a "My Learning Profile" view. It showed the memory graph filling in Hindsight Cloud, but gave no before/after metrics — [dev.to CodeCoach](https://dev.to/keshavanandtezz/i-built-an-ai-coding-mentor-that-never-forgets-your-mistakes-using-hindsight-memory-2agl)
- Other entries (seen only as search snippets, not fetched): TeamSync AI, a project manager that queries Hindsight before responding and can block assigning tasks to a teammate with a poor record ([dev.to](https://dev.to/nani4481/how-we-built-an-ai-project-manager-that-actively-blocks-you-from-trusting-the-wrong-teammate-2fm5)); RecallOps, an incident-response agent that learns from past outages ([dev.to](https://dev.to/anshbnsal/building-recallops-an-ai-incident-response-agent-that-learns-from-past-outages-1ok1)); and an AI group project manager built in 8 hours with Hindsight and Groq ([dev.to](https://dev.to/sinchana_nagaraj/our-ai-pm-remembered-task-owners-without-being-told-twice-1dcn))
- A search for Hindsight or Vectorize hackathon winners returned no winner announcements, only unrelated Qdrant, Vercel and Pinecone hackathons — search, 16 Dec 2026
- Thoughtworks' Technology Radar lists Hindsight, noting it keeps a separate memory bank per user or agent and can be self-hosted or managed — [Thoughtworks Radar](https://www.thoughtworks.com/en-sg/radar/languages-and-frameworks/hindsight) (seen as a search snippet only)

### Inferences
- **Competitor baseline:** expect many "tutor / mentor / PM that remembers your mistakes" entries with a memory panel and a return-visit demo. Sahay's voice-first, non-literate angle is distinctive for Innovation. Its memory story ("remembers stumbles, help fades") overlaps with CodeCoach and Sage.
- **Differentiators to emphasise on memory:**
  1. The agent's *beliefs* visibly evolve (mental model history), not just stored facts.
  2. Cross-elder community learning (Day 1 is already smarter).
  3. Evidence-cited decisions, including the safety STOP.
  4. Two elders, two different behaviours from the same request.
  5. Family corrections that revise beliefs, with the history kept.
  6. Quantified before/after (the plan's chart). CodeCoach had no metrics, so this is an advantage.
- Past entrants leaned on the "opinions with confidence" display, which no longer appears to be a v1.3 recall type. Teams copying old tutorials may hit errors; Sahay should use `proof_count`.

### Gaps
- No official rules, judging notes or winners for any previous Hindsight hackathon were found. Whether the March 2026 event had the same organisers or a Band requirement is unknown.
- The year "2026" for the March posts comes from the CodeCoach post's heading; the post itself shows no year.

---

## 8. Synthesis: which memory-centric features would score highest for Sahay (ranked, each ≤ half a day)?

### Takeaway
The highest-value additions are the ones that make **the agent's own understanding** visibly change, and that make every decision **cite remembered evidence**. Recommended order: (1) "Sahay's Notebook" mental models with a Day-1→Day-21 history slider; (2) evidence chips with `proof_count` and dates on every hint, warning and STOP; (3) the community-bank cold start; (4) two grandparents, two memories; (5) the reflect "lesson plan" with `response_schema` (fixes latency and adds technical depth); (6) directives plus Memory Defense as "Sahay's promises". The other ideas are cheaper extras.

### Cited Findings
- The rubric (from the team's PDF, via PLAN.md) weights Use of Hindsight Memory at 25%: "Is memory central to the value proposition? Does the agent clearly improve over time?" It asks for a before/after, improvement across interactions, recall of context from days or weeks ago, learned preferences and domain expertise — [team plan, local file c:\Users\Charvitha\Desktop\hackathon\PLAN.md, quoting the problem-statement PDF]
- The Hindsight features each idea depends on are cited in sections 1–5: mental models and history ([Mental models API](https://hindsight.ai/oss/developer/api/mental-models)); `based_on` and `response_schema` ([Reflect API](https://hindsight.ai/oss/developer/api/reflect)); `proof_count`, `source_fact_ids`, `temporal_window` and `trace` ([Recall API](https://hindsight.ai/oss/developer/api/recall)); directives and disposition ([Memory banks API](https://hindsight.ai/oss/developer/api/memory-banks)); Memory Defense and multilingual support ([README](https://github.com/vectorize-io/hindsight)); `timestamp`, `document_id`, tags and `observation_scopes` ([Retain API](https://hindsight.ai/oss/developer/api/retain)); knowledge banks ([blog](https://hindsight.ai/oss/blog/2026/11/24/knowledge-banks))

### Inferences
**Ranked feature ideas** (effort assumes Claude Code builds it; "Crit" = judging criteria lifted)

| # | Idea | Status | Hindsight features | What judges see (≤10 s) | Effort | Crit | Risk / note |
|---|---|---|---|---|---|---|---|
| 1 | **Sahay's Notebook about Amma**: 3–4 mental models ("How Amma learns", "Amma's usual slips per app", "What Amma does alone", "Amma's people and words") with a **Day 1→21 history slider and highlighted diffs** | NEW (upgrades the plan's "memory pages") | `create_mental_model` + `refresh_after_consolidation`, `get_mental_model_history`, `based_on` | The agent's understanding of Amma rewriting itself over 3 weeks | ½ day | Memory, Innovation, UX | Refresh is async; pre-build with the replay simulator. Keep models' tags loose (`tags_match: any`) |
| 2 | **"Why?" evidence chips** on every hint, pre-warning, rescue and STOP ("seen 5×, last 14 Dec") | EXTENDS live memory panel and alerts "with why" | Observations `proof_count`, `source_fact_ids`, `occurred_start`; reflect `based_on` | Recall of context from days or weeks ago, on screen, at the moment it matters | ¼–½ day | Memory, Technical | Keep chip text short and English-subtitled for judges |
| 3 | **Community memory cold start: "every grandmother teaches the next"**: de-identified stumble patterns pre-warn a brand-new elder on Day 1, labelled "learned from other elders", then hand over to "Amma's own pattern" | NEW (B4 had a related "elder-to-elder guides" idea) | Separate `community-stumbles` bank, anonymiser step, Memory Defense, `observation_scopes: shared` | Day 1 is already smarter than a generic assistant; learning at the population level = domain expertise | ½ day | Innovation, Memory, Impact | Must show the privacy pipeline (no names, numbers or amounts). Seed it with replayed synthetic elders |
| 4 | **Two grandparents, two memories**: the same Telugu request gives Amma and Nanna different guidance | NEW | Per-elder banks plus a shared `family` bank | Personalisation proven side by side | ¼ day (a second replay persona) | Memory, UX | Keep both personas clearly different (one confuses colours, one has mastered calls) |
| 5 | **Session "lesson plan"**: one reflect at task start with `response_schema` {skip steps, hint level per step, warn-before step + line, personal line, cited IDs}; the per-tap loop runs locally | NEW (architecture) | `reflect` + `response_schema` + `include.facts`; mental model reads (no LLM) | A fast, smooth demo, plus a "Lesson plan from memory" card that shows what memory decided | ½ day | Technical, Memory | Handle `structured_output_error` with a retry, then a generic plan (= memory OFF behaviour) |
| 6 | **Sahay's Promises**: safety and teaching rules as Hindsight **directives**, plus **Memory Defense** on all banks; STOP cards show the directive that fired; demo: Amma says her PIN aloud and the memory shows it blocked or redacted | NEW (the plan has its own scrubber) | Directives, `based_on.directives`, `memory_defense` policy | Safety is enforced inside the memory layer, and you can see it | ¼–½ day | Technical, Impact | Test whether 4–6 digit PINs are detected; keep the regex scrubber too |
| 7 | **Two personalities, one memory**: tutor bank with empathy 5; guardian (scam) bank with skepticism 5 and literalism 4; the scam check is a guardian reflect with structured `{verdict, reasons, cited_memories}` | NEW | Disposition traits, separate bank or tags, `response_schema` | "Gentle teacher, strict guard", both built on what Sahay remembers about Amma | ¼ day | Innovation, Technical | Disposition affects reflect only, so the scam check must use reflect (fine: it is not per-tap) |
| 8 | **What changed since last week**: a family Telegram voice note plus a dashboard card from a time-bounded reflect | EXTENDS weekly digest (NICE) | `temporal_window`, `query_timestamp`, backdated `timestamp` on retain | Temporal reasoning over weeks, in plain language | ¼ day | Memory, Impact | Needs the backdated replay (rule 3 in section 5) |
| 9 | **Belief revision by family**: the son corrects a belief; the notebook shows before/after and why; plus a **"Forget this" button** | EXTENDS Teach Sahay | Observations refined (history kept), `DELETE documents/{id}`, mental model refresh | Memory that can be corrected and forgotten, so families can trust it | ¼ day | Memory, Impact, Technical | Refresh is async: show an "updating…" state |
| 10 | **Learned routines (not typed in)**: "Calls chinna on Sunday evenings" appears as an observation after 3 Sundays (`proof_count` 3), and only then triggers the nudge | EXTENDS routine nudges (NICE) | Observations from timestamped experience facts, entity links | Sahay discovered the habit itself | ¼ day | Memory | Depends on consolidation wording; verify in replay |
| 11 | **"Sahay just learned…" live toast** plus a family Telegram ping on milestones ("Amma video-called alone for the first time!") | NEW | Consolidation webhooks or the Operations API | Learning happening live in the demo | ¼ day | Memory, UX | Pre-recorded fallback if consolidation is slow |
| 12 | **Memory growth chart**: number of observations, average `proof_count`, and number of mental model versions over the 21 replayed days, next to the plan's prompts/wrong-taps chart | EXTENDS learning chart | Recall `types=["observation"]`, observation scope counts, mental model history | Memory growing while the help needed shrinks | ¼ day | Memory, Technical | — |
| 13 | **Her own words as entities**: guarantee entities for nicknames ("chinna" → Arjun) and app nicknames ("pachha app" → WhatsApp), with Telugu script preserved; show the Cloud graph clip | EXTENDS Her People and Words | `entities`, `resolve_entities`, multilingual native script, Cloud UI | Sahay speaks her language, literally | ¼ day | Memory, UX | Retain an English event line plus Telugu words in metadata |
| 14 | **Sahay starter template plus interview seed knowledge**: `bank-template.json` plus `*.md` from grandparent interviews; a new elder is onboarded in one call | NEW | Bank templates (self-driving-agents pattern) | Productised, research-based memory | ¼–½ day | Technical, Impact | Template schema unverified; fall back to `update_bank_config` + `create_directive` + `create_mental_model` |
| 15 | **App knowledge bank**: real-app help (screenshots or PDFs) as a knowledge bank attached to each elder bank, so reflect combines "how the app works" with "how Amma learns" | NEW | Knowledge banks | Two kinds of memory: facts about apps vs facts about her | ¼–½ day | Technical | Lower judge visibility; do it only if time allows |
| 16 | **Memory X-ray drawer**: recall `trace` timings, four-channel scores, tag filters | NEW | `trace`, `scores` | Technical depth for judges who want it | ¼ day | Technical | Keep it hidden behind a judge toggle |
| 17 | **Band "Sahay Crew"** (Lead, UI, Memory, QA Claude Code agents; humans approve) plus **Hindsight memory for the coding agents themselves** | NEW (makes "use Band" concrete) | Band rooms and task board; `hindsight-coding-agents` | "Memory used twice": in the product and in the build | Setup ~1–2 h | Required tool, Technical, content | Confirm Windows support and the organisers' definition |

**Suggested demo additions (fit the plan's 90 s script):**
- After "Day 12", flash the **Notebook history slider** (Day 1: "Doesn't know where Favourites is" → Day 12: "Finds the star alone; still slips onto Recents about 1 in 4 times; warn at step 2").
- During the pre-warning, show the **evidence chip** ("seen 5×, last Sunday").
- 5-second **Amma vs Nanna** split screen.
- One line: "Day 1 for a brand-new grandmother is already smarter, because of what 37 other grandmothers taught Sahay" (community bank).

**What to keep from the plan unchanged:** the ON/OFF toggle, the Day 1 / Day 12 switch (implement it as pre-built banks), the learning chart, and the "I'm Lost" rescue with its home-base memory. These are already strong. The ideas above make the memory *behind* them visible and verifiable.

### Gaps
- Effort estimates are my own judgement, not measured.
- How much the judges value Band usage, and how they define it, is unknown.
- Whether consolidation turns the replayed event lines into clean observations like "slips onto Recents" depends on extraction quality with Groq models. Validate with a 30-minute spike on Day 1, before building ideas 1, 2, 10 and 12 on top of it.
