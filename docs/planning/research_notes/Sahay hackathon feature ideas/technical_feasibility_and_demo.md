# Technical feasibility, risk ratings and demo strategy for Sahay (voice-first Telugu phone tutor, 4-day hackathon)

Research date: 16 Dec 2026. Hackathon starts around 18 Dec 2026. Several facts below changed in 2026, two of them in ways that break the current PLAN.md: `qwen/qwen3-32b` has been shut down on Groq, and Groq's free-tier limits may now be 100 requests per day per model. Anything marked "verify on Day 1" should be checked in the team's own consoles before any code depends on it.

---

## 1. Telugu speech: quality of Groq Whisper, Sarvam, AI4Bharat, Bhashini, Google and the browser for Telugu and Telugu-English code-mixing; safest pick and fallback

### Takeaway
Stock Whisper (and therefore Groq Whisper) is weak on Telugu: zero-shot character error rates are about 75-100%, and it sometimes outputs the wrong language or script. Sarvam Saaras (v3/v4) is the safest live STT choice: it is built for Indian languages, supports Telugu-English code-mixing, has a cheap REST API, and lands in the same accuracy band as the best alternatives (about 26-29% Telugu WER in one third-party table). For TTS, Sarvam Bulbul v3 is the natural pick. The most reliable approach for the demo is to **pre-generate and cache the audio for all scripted Telugu lines**, so the live demo barely depends on a live TTS call. Browser TTS is **not** a dependable Telugu fallback on desktop Chrome.

### Cited Findings
**Groq Whisper / Whisper-large-v3 on Telugu**
- A Telugu fine-tune's model card reports zero-shot Whisper-large-v3 Telugu CER of **82.65% on FLEURS** and **103.03% on Common Voice 25** (74.67% combined). The fine-tuned model reached 13.5% CER / 47.1% WER on FLEURS, which the card describes as a "~5.7x CER reduction over Whisper zero-shot". These are publisher numbers, not an independent benchmark. — [BuzzASR/telugu model card](https://huggingface.co/BuzzASR/telugu)
- Another FLEURS-trained large-v3 Telugu fine-tune reports about 48.7% WER on its own eval set, so even fine-tuned Whisper sits around 40-50% WER on read Telugu speech. — [KhushiDS/whisper-large-v3-Telugu](https://huggingface.co/KhushiDS/whisper-large-v3-Telugu/raw/main/README.md)
- One developer reported Whisper returning Telugu, Malayalam and Nepali audio "in a different language entirely". — [OpenAI community thread](https://community.openai.com/t/issue-with-whisper-asr-incorrect-language-transcription-for-malayalam-nepali-telugu-and-others/972959)
- A 2026 paper defines "script collapse" (fluent output in the wrong writing system). 21 of 100 model-language pairs showed it, and 20 of those 21 involved Whisper. Whether Telugu is among them was not confirmed. — [arXiv 2604.08786](https://arxiv.org/html/2604.08786)
- Whisper also hallucinates or loops on silent or low-confidence audio. The recommended fix is voice-activity detection before transcription. — [dev.to: Whisper hallucination on silence](https://dev.to/nareshipme/whisper-hallucination-on-silence-why-your-transcript-loops-the-same-phrase-2pg4)
- The practical fix for wrong-language output is to set the language explicitly and make sure the task is "transcribe", not "translate". — [Simplismart Whisper troubleshooting](https://docs.simplismart.ai/troubleshooting-faq/whisper-troubleshooting)
- Groq's rate-limit page lists whisper-large-v3 and whisper-large-v3-turbo at **10 RPM / 100 RPD**, with 1.8K audio-seconds per hour and 7.2K per day. The page labels this table as Developer-plan base limits; see section 2 for the conflict. — [Groq rate limits](https://console.groq.com/docs/rate-limits.md)
- Groq's only TTS models are Orpheus English and Arabic (moved from PlayAI in Jan 2026), so Groq cannot speak Telugu. — [Groq changelog](https://console.groq.com/docs/changelog)

**Sarvam AI (Saaras / Saarika STT, Bulbul TTS)**
- Saarika v2.5 is legacy and "will be deprecated soon". Sarvam recommends Saaras v3 with `mode="transcribe"`. Saarika's only published figure is an 18.32% average WER on Vistaar across 11 languages, with no Telugu breakdown. — [Sarvam Saarika docs](https://docs.sarvam.ai/api/getting-started/models/saarika.md)
- Saaras V4 was released on 25 Sep 2026. It covers all 22 Indian languages plus English, with modes `transcribe`, `translate` (to English), `translit`, `verbatim` and `codemix` (keeps English words in English script inside native-script text). Streaming time to first token is under 150 ms. No Telugu-specific WER is published. — [Sarvam blog: Introducing Saaras V4](https://www.sarvam.ai/blogs/introducing-saaras-v4)
- Sarvam's Telugu page says Saaras "handles mid-sentence switching between Telugu and English" and claims "industry-leading" Telugu WER, without giving numbers. REST accepts 10+ formats, including **WebM** (what browsers record) and MP3/WAV. Base price is ₹0.49 per minute. — [Sarvam Telugu STT page](https://www.sarvam.ai/apis/speech-to-text/telugu)
- Sarvam reports an aggregate 19.31% WER on IndicVoices across 10 languages, with no Telugu split. — [Sarvam speech-to-text page](https://www.sarvam.ai/speech-to-text)
- **The only independent Telugu comparison found** is a preprint table. It gives Telugu WER of **Saaras v3 28.7%, Gemini 3 Flash 28.9%, IndicConformer 26.4%** and the authors' own model 25.1%. The preprint's provenance is unverified. — [SraVaani 1.0, arXiv 2608.08235](https://arxiv.org/pdf/2608.08235)
- Bulbul v3 TTS supports Telugu among 11 languages. Sarvam claims sub-250 ms first byte with WebSocket streaming. — [Sarvam TTS page](https://www.sarvam.ai/text-to-speech)
- TTS prices: Bulbul v3 ₹3.00 and Bulbul v4 Flash ₹2.00 per 1,000 characters. STT is ₹0.49 per minute. Every verified user gets **₹100** in free credits that never expire. When credits run out, requests fail with **HTTP 402**, which is a different error from a 429 rate limit. — [Sarvam pricing docs](https://docs.sarvam.ai/api/pricing.md). This conflicts with the marketing pages, which say "₹1,000 free credits" ([Sarvam API pricing](https://sarvam.ai/api-pricing)) and "100 credits free" ([Sarvam Telugu STT page](https://www.sarvam.ai/apis/speech-to-text/telugu)).
- On pay-as-you-go, the rate limits are 150 req/min for STT REST and TTS REST. — [Sarvam rate limits](https://docs.sarvam.ai/api/ratelimits.md). A search snippet from another Sarvam page instead says Bulbul v3 Starter is limited to 30 req/min. Either limit is far above demo needs.

**AI4Bharat IndicConformer / Vistaar**
- IndicConformer-600M-multilingual is an MIT-licensed hybrid CTC+RNNT Conformer covering 22 languages, including Telugu. A monolingual Telugu model also exists. — [AI4Bharat IndicConformerASR GitHub](https://github.com/AI4Bharat/IndicConformerASR); [HF model page](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual)
- There is an open request for Hugging Face to add hosted inference for this model, which suggests no ready serverless API. — [HF InferenceSupport discussion](https://huggingface.co/spaces/huggingface/InferenceSupport/discussions/1317)
- The Vistaar benchmark shows WER varying from 13.6 (Hindi) to 48 (Sanskrit) across Indian languages for the same model family. Language matters a lot. — [Vistaar paper](https://arxiv.org/pdf/2305.15386)

**Bhashini**
- Developer keys appear only after a review by the Digital India BHASHINI Division team, so the wait has to be budgeted. Unauthorised commercial use is prohibited without written approval. — [ProductGrowth Bhashini integration guide](https://productgrowth.in/insights/ai-ml/bhashini-api-integration-guide-indian-languages/)
- The API needs a two-step pipeline: first a config call to get the pipeline ID for ASR, NMT or TTS chains, then a compute call to the Dhruva inference endpoint. — [Bhashini API docs](https://bhashini.gitbook.io/bhashini-apis/)

**Google Cloud**
- Chirp 3 STT lists Telugu (te-IN) and is available only through the Speech-to-Text V2 API. One version of the page marks Telugu as **Preview**. — [Google Chirp 3 model](https://cloud.google.com/speech-to-text/v2/docs/chirp_3-model?hl=en)
- Chirp 3 HD TTS lists te-IN in its language table. — [Google Chirp 3 HD voices](https://docs.cloud.google.com/text-to-speech/docs/chirp3-hd)

**Microsoft voices (useful for pre-generating audio)**
- Azure has Telugu neural voices **te-IN-MohanNeural** (male) and **te-IN-ShrutiNeural** (female). — [Azure TTS announcement](https://techcommunity.microsoft.com/t5/azure-ai/azure-neural-text-to-speech-updates-51-new-voices-added-to-the/ba-p/1988418). The unofficial `edge-tts` Python library uses the same two voice IDs for Telugu. — [HF Space edge-tts language map](https://huggingface.co/spaces/Musabbirkm/ContentVoiceGen/raw/main/edgeTTsLang.py)

**Browser Web Speech API**
- Desktop Chrome ships a limited set of about 19 voices across 15 languages, all of which need an internet connection. Desktop trails Android and ChromeOS in language coverage. Telugu is not confirmed in that set. — [Readium: SpeechSynthesis in browsers and OSes](https://readium.org/speech/docs/WebSpeech.html)
- `getVoices()` loads asynchronously, so code must wait for the `voiceschanged` event. — [MDN getVoices](https://developer.mozilla.org/en-US/docs/Web/API/SpeechSynthesis/getVoices)
- Speech *recognition* in Edge is reported to fail with "language not supported" regardless of language. Chrome's recognition language list was not retrievable. — [Microsoft Q&A](https://learn.microsoft.com/en-us/answers/a/2054895); [Chrome Web Speech API blog](https://developer.chrome.com/blog/voice-driven-web-apps-introduction-to-the-web-speech-api)
- Google AI Studio lists a "Gemini Transcribe 1" model on the free tier (30 RPM, 300 RPD). Its Telugu support was not checked. — [AI Studio rate limits](https://aistudio.google.com/docs/rate-limits.md.txt)

### Inferences
- **Swap the STT primary from Groq Whisper to Sarvam Saaras v3/v4** (REST, WebM upload, `language=te-IN`). Use `mode=codemix` or `transcribe` to get Telugu text. Saaras's `translate` mode returns English directly, which the LLM reads more reliably. Keep Groq Whisper (forced `language="te"`) only as a second fallback. This is a cheap, high-value change.
- **The demo depends on intent, not on a perfect transcript.** There are only about 5 tasks and a few family names. Map whatever the STT returns to a fixed list of intents (strict JSON enum, section 2), plus a keyword or fuzzy-match fallback on Telugu and romanised words such as "వీడియో", "కాల్", "chinna", "డబ్బులు". A 28% WER is enough to pick one of five intents.
- **Make voice input optional for every action.** Add a picture-tile fallback: tap the grandson's photo, or tap the "video call" picture. This is a real UX feature for non-readers, and it is also the insurance if the microphone or STT fails on stage.
- **TTS strategy:**
  - Have Telugu-speaking team members write and check every scripted line (step lines, praise, corrections, lost-rescue, STOP).
  - Pre-render them all once with Bulbul v3 into static MP3s (a "voice pack") and serve them from the frontend.
  - Call live TTS only for dynamic lines (names, amounts), and cache by text hash.
  - If Sarvam fails, play the pre-rendered generic line and show the subtitle.
  - ₹100 of credit is about 33K characters of Bulbul v3, roughly 300-500 short lines, which is enough for a pre-rendered pack but tight for repeated testing. Top up about ₹500 on Day 1 and handle HTTP 402 explicitly.
- **Browser TTS is a last resort only.** Test `speechSynthesis.getVoices()` for `te` on the actual demo laptop. Microsoft Edge on Windows may expose online Microsoft voices (Shruti/Mohan), and Android Chrome likely has Google's Telugu voice. Neither is verified.
- **Rule out for a 4-day build:** IndicConformer (needs self-hosted GPU and NeMo), Bhashini (approval wait and a two-step pipeline API), and Google Cloud (billing account and V2 API setup) are all high-friction for non-coders, for no clear accuracy gain over Sarvam.
- Telugu-specific danger: grandparents' speech is conversational and dialectal, and recorded on a laptop mic in a noisy hall. Benchmark WERs are optimistic. The QA lead should test with 10-20 real recordings from the grandparent interviews on Day 1.

### Gaps
- No vendor-published Telugu-only WER for Saaras v3/v4, and no independent Telugu benchmark for Bulbul TTS naturalness. The only head-to-head Telugu table is an unverified preprint.
- No official Telugu WER for IndicConformer was found (the HF card is gated).
- I could not confirm whether Chrome's `webkitSpeechRecognition` accepts `te-IN`, or whether desktop Chrome exposes a Telugu `speechSynthesis` voice. Test on the demo machine.
- Sarvam's REST STT maximum audio length per request was not found (often quoted as about 30 s; unverified). Keep utterances short or use the batch or streaming API.
- Whether Groq's Whisper accepts a prompt or vocabulary hint for Telugu names was not checked.

---

## 2. Groq free-tier limits and function-calling reliability for gpt-oss-120b / qwen3-32b; patterns for robust tool calls

### Takeaway
**`qwen/qwen3-32b` no longer exists on Groq** (shut down 17 Jul 2026). The usable models are `openai/gpt-oss-120b`, `openai/gpt-oss-20b` and `qwen/qwen3.8-27b`. Free-tier limits are disputed: older figures are 30 RPM / 1,000 RPD per model, but Groq's own page now shows **10 RPM / 100 RPD** per model (including Whisper), consistent with a reported 14 Dec 2026 cut. Groq tool calling on gpt-oss has documented `tool_use_failed` problems. The robust pattern is to **skip native tool calling** and use Groq **strict structured outputs** (supported on gpt-oss), inside a deterministic step engine where the LLM only classifies intent and phrases language.

### Cited Findings
**Model availability**
- `qwen/qwen3-32b` and `llama-4-scout` were shut down on **17 Jul 2026**. The recommended replacement is `openai/gpt-oss-120b`. `llama-3.1-8b-instant` and `llama-3.3-70b-versatile` were shut down on 16 Aug 2026. `qwen/qwen3.8-27b` (multimodal, tool use, JSON mode) replaced qwen3.6-27b in Sep 2026. `qwen3-vl-32b` is Enterprise-only. — [Groq changelog](https://console.groq.com/docs/changelog)
- A list of 2026 shutdowns notes they affect the free and Developer tiers, while "enterprise contracts are not affected". The same source advises loading the model name from config, because deprecations happen at short notice. — [Grizzly Peak Software, 7 Dec 2026](https://www.grizzlypeaksoftware.com/articles/p/groq-free-tier-in-2027-whats-left-after-a-year-of-cuts-veoij16h)

**Free-tier limits (conflicting)**
- Groq's current rate-limit page lists openai/gpt-oss-120b, gpt-oss-20b and qwen3.8-27b at **10 RPM, 100 RPD, 8K TPM, 200K TPD**, and both Whisper models at **10 RPM, 100 RPD**. The page introduces the table as "base limits for the Developer plan". Limits apply **per organization**, not per user or key. Responses carry `x-ratelimit-*` headers, and `retry-after` is set on 429s. — [Groq rate limits (md)](https://console.groq.com/docs/rate-limits.md)
- A 7 Dec 2026 article lists free-tier gpt-oss limits as **30 RPM / 1,000 RPD / 8K TPM / 200K TPD**, and Whisper as 20 RPM / 2,000 RPD. It also notes "an unverified report" of a Groq email announcing **10 RPM and 100 RPD per model from 14 Dec 2026**. It advises that cached tokens do not count toward rate limits, so system prompts should be kept identical. — [Grizzly Peak Software](https://www.grizzlypeaksoftware.com/articles/p/groq-free-tier-in-2027-whats-left-after-a-year-of-cuts-veoij16h)
- Another guide repeats "14 December 2026 reduces free tier cap to 100 requests per model daily", without a primary source. — [Activepieces, 7 Dec 2026](https://www.activepieces.com/blog/groq-free-tier-daily-request-limits-2026-guide)

**Tool-calling reliability**
- `tool_use_failed` 400 errors on gpt-oss have several reported causes: JSON wrapped in XML-like function tags, and arguments failing schema validation (an array sent where an object was expected). — [Groq community: tool use fail rate](https://community.groq.com/t/tool-use-fail-rate-increases-recently/438); [Groq community: tool calling errors on both gpt-oss models](https://community.groq.com/t/tool-calling-errors-on-both-gpt-oss-models/406)
- Groq staff acknowledged a bug in how `tool_choice=required` is handled for GPT-OSS. Users also note that gpt-oss returns no error when it skips a tool call, unlike other models. — [Groq community thread, post 30](https://community.groq.com/t/gpt-oss-120b-ignoring-tools/385/30); [post 11](https://community.groq.com/t/gpt-oss-120b-ignoring-tools/385/11)
- Frameworks hit "Failed to call a function" 400s where the model produced plain text instead of a tool call. — [Agno issue #4090](https://github.com/agno-agi/agno/issues/4090); [LangChain issue #34155](https://github.com/langchain-ai/langchain/issues/34155)
- **Groq structured outputs:** `strict: true` is supported on `openai/gpt-oss-20b`, `openai/gpt-oss-120b` and `qwen/qwen3.8-27b`. Groq states that strict mode never errors or produces invalid JSON. Requirements: every property listed in `required`, `additionalProperties: false`, and optional fields modelled as nullable. Enums, anyOf and $defs are supported. **Structured outputs cannot be combined with streaming or tool use.** Schema conformance does not guarantee semantic correctness. — [Groq structured outputs docs](https://console.groq.com/docs/structured-outputs)

### Inferences
- **Fix PLAN.md now.** Replace "gpt-oss-120b / qwen3-32b" with:
  - **Primary:** `openai/gpt-oss-120b`.
  - **Fallback:** `openai/gpt-oss-20b`, which has its own separate 100-RPD bucket and is faster.
  - **Third option:** `qwen/qwen3.8-27b`.
  
  Put the model names in an environment config.
- **Rate-limit budget (worst case 100 RPD per model, per organization).** One guided task might use 1 intent call, plus up to about 6 "phrase this step" calls, plus 1 Whisper call. That is about 10-15 tasks per day per model for the **whole team**, and Claude Code's testing will burn this quickly. Mitigations:
  - Check the console Limits page on Day 1.
  - Move to Groq's paid Developer plan if possible (per-token billing; cost likely a few dollars for a hackathon, unverified).
  - Spread calls across model buckets.
  - Cache LLM outputs by (intent, step, skill level, memory hash).
  - Pre-write spoken lines so the LLM is needed only for free-form utterances.
  - Use a mock LLM in automated tests and in the replay simulator. Never call Groq from the 40-session simulation.
- **Recommended architecture (organisers' "handle function calling errors" warning):**
  1. **Deterministic step engine.** The task library is JSON: steps, target element IDs, known mistakes, and pre-written Telugu lines per skill level. The engine decides the next step, hint level, finger position, correctness of a tap and lost-detection. No LLM is involved in any of these.
  2. **The LLM is used for exactly two things:**
     - (a) **Intent and slot extraction.** Strict JSON schema, e.g. `{intent: enum[video_call, send_money, check_pension, send_photo, pay_bill, lost, unknown], contact: enum[known names]|null, amount: number|null, confidence: enum[high, low]}`.
     - (b) **Optional personalisation.** Rewrite a template line using memory, with a strict schema `{line_te, line_en_subtitle}` and a length cap.
  3. **Validate semantically after the schema.** Is the intent allowed? Is the contact in the family list? Is the amount within range? If not, fall back to the template line or ask a confirmation question ("Chinna ki video call cheyyala?" with a yes/no picture).
  4. **Retry policy:**
     - 1 retry with backoff on 429/5xx (honour `retry-after`).
     - Then switch to the fallback model.
     - Then fall back to deterministic templates.
     - Put a 3-4 s timeout on every LLM call so the grandparent never waits in silence.
  5. If native tool calling is used anywhere (for example by the Hindsight LLM wrapper), catch 400 `tool_use_failed`, log `failed_generation`, and retry once without tools.
- This design also scores on "Technical Implementation: handles edge cases". It can be shown as an "AI-off" demo toggle: the tutor still works with generic lines when Groq is unreachable.
- **Keep the safety checker fully rule-based** (unknown number, amount vs. history, "PIN to receive"). Scam SMS text is attacker-controlled. Feeding it to an LLM that makes decisions creates a prompt-injection path. The LLM may only phrase the warning.

### Gaps
- Whether the 10 RPM / 100 RPD figures are the Free plan or the Developer plan is ambiguous on Groq's own page, and was not confirmed by an official announcement. Check the console Limits page.
- Groq Developer-plan pricing for gpt-oss-120b and Whisper was not retrieved.
- No quantitative tool-call failure rate for gpt-oss on Groq was found, only anecdotal threads (some say "not reproducible").
- No data on how well gpt-oss-120b *writes* natural, simple Telugu. Pre-written lines checked by the team avoid this risk.

---

## 3. Vision models that locate a UI element on a screenshot (Gemini Flash, GPT-4o-class, Qwen-VL, OmniParser / ShowUI / UI-TARS): accuracy and feasibility as a stretch goal

### Takeaway
GUI grounding is decent on mobile-style screens: specialised models score about 90% on ScreenSpot-v2, but only 50-60% on hard professional desktop screens. No published grounding benchmark was found for Gemini 3 Flash, and there is an anecdotal report of degraded bounding-box quality. As a stretch goal it is **medium-high risk**. It is only safe if scoped tightly: one-shot "find the green call button on this screenshot", with a human-visible confidence check, demoed on pre-tested screenshots, and never on the main demo path.

### Cited Findings
- ScreenSpot-Pro uses 1,581 instructions on high-resolution professional-app screenshots. The authors observed a "universal decrease in accuracy as the target bounding box size becomes smaller". — [ScreenSpot-Pro paper](https://arxiv.org/pdf/2504.07981v1.pdf)
- Specialised grounding models: V2P reports **92.3% on ScreenSpot-v2** (which includes mobile) and 50.5% on ScreenSpot-Pro. POINTS-GUI-G-8B reports 59.9 on ScreenSpot-Pro. — [V2P paper](https://arxiv.org/html/2508.13634v3); [POINTS-GUI-G](https://arxiv.org/pdf/2602.06391)
- A developer using Gemini 3 Flash at minimal reasoning and high media resolution for UI-element bounding boxes reported quality degrading over about a week, with looping and wrong targets. This is one unverified anecdote. — [Google AI forum](https://discuss.ai.google.dev/t/visual-grounding-capabilities-of-gemini-3-flash-degraded/114529)
- Google says Gemini 3 Flash "implicitly zooms" for fine details, and that enabling code execution gives a 5-10% boost on most vision benchmarks (not GUI-specific). — [Google blog: Agentic Vision in Gemini 3 Flash](https://blog.google/innovation-and-ai/technology/developers-tools/agentic-vision-gemini-3-flash/)
- Gemini free-tier quotas are volatile. A developer forum thread reports Flash free RPD being cut from 250 to 20. Third-party lists range from about 20 to 1,500 RPD depending on model and date. Limits are per project and reset at midnight Pacific. — [Gemini forum: 92% free tier quota cut](https://discuss.ai.google.dev/t/do-they-really-think-we-wouldnt-notice-a-92-free-tier-quota/111262); [Gemini rate limits docs](https://ai.google.dev/gemini-api/docs/rate-limits)
- On Groq, `qwen/qwen3.8-27b` is described as a 27B **multimodal** model with tool use and JSON mode, available on free and Developer tiers. `qwen3-vl-32b` is Enterprise-only. — [Groq changelog](https://console.groq.com/docs/changelog)
- DroidRun's Android agent prefers the **accessibility tree** (text) over screenshots for finding UI elements, and uses vision mode only when needed. It draws a **numbered overlay** on elements (the "set-of-marks" idea). — [DroidRun Portal docs](https://docs.droidrun.ai/v1/concepts/portal-app); [DroidRun README](https://cdn.jsdelivr.net/gh/droidrun/droidrun@main/README.md)

### Inferences
- **Safest stretch design: "pick from candidates", not "find coordinates".**
  - For the 20-screenshot real-app library, the team already hand-labels the button boxes. Upload mode can first try to match the uploaded image to a library screen; a simple image-similarity check is enough.
  - Only for unknown screenshots, call the vision model. Ask it for one bounding box, or for an element label from a short list ("green camera icon", "send arrow", ...). Draw the arrow with Pillow.
  - Show "Sahay is not sure" if the box is tiny, outside the image, or the model's reason doesn't match.
- Big, high-contrast WhatsApp and UPI buttons on phone screenshots are the *easy* end of grounding (ScreenSpot-v2-like, not Pro-like). Accuracy will likely be acceptable on pre-tested screenshots and unreliable on arbitrary ones. **Pre-test the exact 3-4 screenshots used in the demo and record the result.**
- Gemini vs. Groq: Gemini Flash is the better-known choice for boxes. However, the free-tier daily quota may be as low as 20 RPD, so test early and keep a paid key or `qwen3.8-27b` on Groq as an alternative (image support on Groq to verify).
- Don't attempt OmniParser, ShowUI or UI-TARS: they need self-hosted GPU inference, which is too much for 4 days and non-coders.
- Pitch framing: "On a real phone we read the accessibility tree, so we know every button exactly. Vision is only the fallback for apps with unlabeled buttons." This matches how DroidRun works and makes the stretch feature optional to the story.

### Gaps
- No published ScreenSpot score for Gemini 3 Flash or newer Flash versions, and no GPT-4o-class mobile grounding numbers were retrieved.
- Whether Groq's `qwen3.8-27b` accepts image input on the free tier, and how well it grounds, was not verified.
- Current Gemini Flash free-tier RPD for the team's project is unknown. Check the AI Studio rate-limit page.

---

## 4. The real-world path: Android AccessibilityService screen reading and overlay, and Google Play's 2025-2026 restrictions; what the pitch should say

### Takeaway
A real Sahay would be an Android app using an AccessibilityService (to read the screen's UI tree and see taps and screen changes) plus an overlay (to draw the finger and circle). DroidRun's Portal app proves the technique. Google Play only lets apps whose *primary purpose* is helping people with disabilities declare `isAccessibilityTool`. "Assistants" and "automation tools" explicitly don't qualify, and **autonomous AI actions via the accessibility API are prohibited** except for verified accessibility tools. Sideloaded apps are blocked from accessibility access by default on Android 13+. The pitch should present Sahay as an **accessibility tool that guides and never acts**, and treat "go there for me" or "press Back for her" as careful, user-confirmed single actions.

### Cited Findings
- DroidRun's Portal is an Android accessibility service. It extracts the current UI state (the accessibility tree with element properties), passes it to the host agent over ADB, executes commands, and shows a numbered overlay. Setup requires enabling the accessibility service, and some sources say overlay permission too. — [DroidRun Portal docs](https://docs.droidrun.ai/v1/concepts/portal-app); [droidrun-mcp-server](https://github.com/chukfinley/droidrun-mcp-server)
- Play policy: only services "designed to help people with disabilities access their device" qualify, and they "must support people with disabilities as their primary purpose". A general voice assistant that happens to help some users does not qualify. Declared tools must explain the accessibility need (with a video). — [Google Play AccessibilityService policy](https://support.google.com/googleplay/android-developer/answer/10964491?hl=en)
- Play policy names "antivirus software, automation tools, assistants", monitoring apps, cleaners, password managers and launchers as examples of apps that are **not** accessibility tools. — [Google Play AccessibilityService policy](https://support.google.com/googleplay/android-developer/answer/10964491?hl=en)
- Play policy: use of the API that "enables an app to autonomously initiate, plan, and execute actions or decisions is strictly prohibited". Behaviour that "follows a static, human-defined script" is allowed. Verified accessibility tools "may use the Accessibility API for autonomous functionality". — [Google Play AccessibilityService policy](https://support.google.com/googleplay/android-developer/answer/10964491?hl=en)
- Non-accessibility-tool apps need an in-app prominent disclosure and affirmative consent. Undeclared or deceptive use can lead to suspension or account termination. — [Google Play AccessibilityService policy](https://support.google.com/googleplay/android-developer/answer/10964491?hl=en)
- On Android 13+, "restricted settings" block sideloaded apps (those not installed via an app-store installer API) from getting accessibility access until the user manually allows it in App info. — [Android Help: restricted settings](https://support.google.com/android/answer/12623953?hl=en); [ESET KB on the same restriction](https://support.eset.com/en/kb8366-accessibility-restriction-on-android-13-for-apps-installed-from-apk-file)
- A secondary source claims Google's "Enhanced Verification" Play Protect tier, first tested in India, can automatically block sideloaded apps that request accessibility, SMS or notification access, with no user override. This is unverified and from a weak source. — [WebProNews](https://www.webpronews.com/googles-quiet-crackdown-how-androids-new-app-verification-system-is-reshaping-the-sideloading-debate/)

### Inferences
- **Recommended pitch wording:** "In the real world, Sahay is an Android accessibility tool for elders with low vision, low literacy and age-related motor and cognitive difficulties. It reads the screen through Android's accessibility service, the same API TalkBack uses, and draws the finger overlay. It **guides; it never taps Pay or acts on its own**. That is both our safety principle and what Google Play's accessibility policy requires. We'd distribute through Play as a declared accessibility tool, never as a sideloaded APK."
- Two plan features touch the "autonomous actions" line and should be described carefully:
  - "**go there for me**" (4b.4)
  - "**an Android helper app can … press Back for her**" (section 4b)
  
  Frame them as a single, user-requested, pre-scripted navigation (allowed as a "static, human-defined script"), not as AI agent actions. Never claim Sahay "uses the phone for her".
- Whether low literacy or old age counts as "disability" for `isAccessibilityTool` is a judgment call by Google. Say this honestly in Q&A ("we'd target the accessibility-tool declaration; otherwise we'd use the prominent-disclosure path").
- Name a partnership route as an alternative: OEM or telecom pre-install, or bank and UPI apps embedding Sahay's guidance layer via an SDK, which needs no accessibility API. This also fits the "who pays" impact story.
- Competitor and positioning slide: DroidRun, Gemini Live and Copilot Vision *do* tasks for the user. Sahay *teaches* the user and remembers them. This is also the policy-safe side of the line.

### Gaps
- No official 2025-2026 dated change to the Play AccessibilityService policy was found on the policy page. It is unclear when the "autonomous actions" clause was added.
- India-specific enforcement of developer verification or Enhanced Verification for sideloaded accessibility apps was not confirmed by an official Google source.
- How "Be My Eyes"-style apps are classified under this policy was not researched (Be My Eyes uses the camera, not an AccessibilityService).

---

## 5. What makes AI-agent hackathon demos win, and which demo failures to prevent

### Takeaway
Winners pick a problem a judge understands in one sentence. They show *behaviour change* live rather than describing it, treat memory as core infrastructure (a memory-hackathon winner built exactly a patient app plus a caregiver dashboard on Groq), and make what the AI changed visible. Most losses come from weak storytelling, demos hidden behind long explanations, and live-demo fragility (cold starts, rate limits, network). For Sahay, that means:
- a pre-seeded Day 1 vs. Day 12 memory state;
- a live "memory used" panel;
- one measured before/after chart;
- an offline-capable demo mode;
- a recorded backup video.

### Cited Findings
- Patterns attributed to AI hackathon winners:
  - a problem a judge can understand in one sentence;
  - a demo that shows the idea turning into behaviour;
  - showing why AI is necessary;
  - visible execution and an obvious audience;
  - stating limits honestly.
  
  Failure modes: strong idea with no demo; a demo with no audience "looks like a toy"; impact claims without evidence; "hiding the demo behind a long explanation"; adding features instead of clarity. (Opinion piece with no quantitative data.) — [dev.to: What AI hackathon winners have in common](https://dev.to/jsb-securedme/what-ai-hackathon-winners-actually-have-in-common-1kla)
- Convolve 4.0 (IIT Madras, Feb 2026) 1st place, **Masthishq**: a multimodal "cognitive prosthesis" agent using Llama 3 on Groq, with a **caregiver dashboard for memory management** and a patient app with an animated avatar. It recognises people and retrieves long-term memories ("this is your sister"). The write-up says the winners "treat memory and retrieval as core infrastructure rather than add-ons" and "improve over time". The 3rd-place winner wrote outcome feedback back into memory so the system "learns which interventions work". — [Qdrant blog: Convolve 4.0 winners](https://qdrant.tech/blog/iit-hack-winners/)
- A 2026 memory-focused hackathon (Cognee, Jun-Jul 2026) judged on Impact, Creativity, Technical Excellence ("clean, maintainable code"), **depth of use of the memory lifecycle APIs**, UX, and **Presentation quality** ("demo, README and submission clearly explain problem, solution, impact"). — [WeMakeDevs Cognee hackathon](https://archive.wemakedevs.org/hackathons/cognee)
- A live, working app earns more credit than a video alone, because judges can try it. — [Towards Data Science: How to join and win hackathons with AI](https://towardsdatascience.com/how-to-join-and-win-hackathons-with-ai-ec055e2b5482/)
- One guide advises recording a successful run to replay instead of risking a live demo (its author admits this is controversial). — [LevelUp: How to win a hackathon](https://levelup.gitconnected.com/how-to-win-a-hackathon-ee740c6d47db)
- Keep the main branch demo-safe and push risky changes to a feature branch. Teams with strong builders often freeze in Q&A because "nobody owns the story". — [Masai School AI hackathon guide 2026](https://www.masaischool.com/blog/how-to-win-an-ai-hackathon-in-2026-full-guide/)
- Define the "aha moment" you want judges to remember and close by tying it to impact. Spend the final hours on a working demo, video, README and clean submission. — [AngelHack: hackathon tips for winners](https://angelhack.com/blog/hackathon-tips-for-winners/)
- Prefer one clear, working user journey over many half-finished features. — [Reskilll: winning strategies](https://blogs.reskilll.com/winning-strategies-how-to-dominate-the-leaderboard-in-coding-hackathons/)
- A JetBrains judge write-up (June 2026; only the search snippet was readable, the page returned 403) advises putting the judge in the user's position and walking them through what happens. — [JetBrains AI blog: notes from the judging table](https://blog.jetbrains.com/ai/2026/06/how-to-win-a-hackathon-notes-from-the-judging-table/)
- **Hosting failure mode:** Render free web services spin down after **15 minutes** without traffic. The next request triggers a spin-up of "**about one minute**" behind an interstitial page. **Local filesystem changes are lost on spin-down.** Paid instances don't spin down. — [Render: do apps sleep](https://render.com/articles/do-render-apps-sleep-or-have-cold-starts); [Render free docs](https://render.com/docs/free)
- Hindsight specifics useful for demo design:
  - `retain` calls an LLM to extract facts, entities and time data, so it costs LLM calls per write.
  - **Mental models** are standing answers that Hindsight rewrites in the background. Reading one is "a database read with no retrieval and no LLM call", so it is fast at session start.
  - Banks are strictly isolated.
  - Hindsight Cloud has a dashboard, and self-hosting includes a UI.
  
  — [Hindsight README](https://raw.githubusercontent.com/vectorize-io/hindsight/HEAD/README.md). The architecture organises memory into world, experience, opinion and observation networks, with retain/recall/reflect operations. — [Hindsight paper, arXiv 2512.12818](https://arxiv.org/html/2512.12818v1)

### Inferences
- **The demo should be about "she needs less help each time".** Plan section 11 already has this. Concrete protections:
  1. **Pre-seeded memory banks.** Keep separate Hindsight banks: `amma_day1` (empty or minimal), `amma_day12` (filled by running the replay simulator *before* the demo, then frozen) and `amma_nomemory`. The Day 1 / Day 12 switch only changes the bank ID. It doesn't depend on live `retain` finishing in time, since retain is LLM-backed and possibly slow or asynchronous.
  2. **Live memory panel.** Show the exact recalled memories driving each decision ("Recalled: 'presses Recents by mistake' → warning shown before step 2"). Also show retain events when the task ends. This makes the 25% memory criterion visible and answers "how is Hindsight used?".
  3. **Use Hindsight mental models as the family-dashboard pages** ("How Amma Learns", "Known Stumbles"). They are fast to read, refreshed by Hindsight itself, and show deeper use of the memory lifecycle than raw recall. This matches judges' interest in "depth of use of memory APIs".
  4. **Offline or degraded demo mode.** The step engine, pre-rendered Telugu audio and pre-seeded banks let the core Day 1 → Day 12 story run even if Groq or Sarvam fail. Show a small status light per service.
  5. **Warm-up checklist 10 minutes before judging:**
     - Ping the backend to defeat Render's roughly 1-minute cold start, or use a paid instance or a host without sleep.
     - Do one full dry run.
     - Check the Groq quota headers.
     - Check Sarvam credit (avoid HTTP 402 on stage).
     - Check the microphone permission in the browser.
     - Use a wired mic or headset.
  6. **Never store state on the Render filesystem.** Spin-down wipes it. Memory goes to Hindsight; the rest goes into a hosted database or the frontend.
  7. **Recorded backup video** of the exact live flow, cued and ready, with English subtitles burned in.
  8. **Story ownership:** one person (the QA and Demo lead) narrates and drives, rehearsed against a stopwatch to 90 seconds. A second person owns Q&A answers on memory, safety and policy (section 4 wording).
- **Common failures to prevent:**
  - **Telugu STT mishears on stage.** Use the pre-tested phrase, a wired mic, the picture-tile fallback and confirmation.
  - **Silent waits while an LLM runs.** Play a filler sound or line within 300 ms; keep a 3-4 s timeout.
  - **Rate limit hit during judging.** The free tier may be 100 RPD per org; keep a separate "demo" Groq org or API key that nobody uses for development.
  - **Browser autoplay blocks audio before the first user gesture.** The first mic press counts as a gesture.
  - **Judges can't read Telugu.** Always show English subtitles and a "Memory used" caption.
  - **Too many features shown.** Cut to Day 1 → Day 12 → memory OFF → lost rescue → scam STOP and Telegram ping. "Real app screenshots" can be a 5-second cut.
- **Measurable before/after:** a chart from the replay simulator alone may look like "fake data". Add a small honest real-world data point: interview 2-3 real grandparents, or have them try the simulator, and report task time or taps before and after a second session, with consent. Even n=3 beats claims with no evidence.

### Gaps
- No judge write-ups specific to the "AI Agents That Learn Using Hindsight" hackathon were found, and no past Hindsight-sponsored winners.
- The JetBrains judging-table article could not be read in full (403).
- No source quantified how often live demos fail or how judges score recorded vs. live demos.
- Hindsight `retain` latency and whether it runs asynchronously in Hindsight Cloud were not confirmed. Measure on Day 1. benchmarks.hindsight.ai reportedly lists latency (not fetched).

---

## 6. Cheap but impressive technical touches that raise the Technical (20%) and UX (15%) scores

### Takeaway
The best-value touches are those that show *engineering discipline around AI unreliability* and make memory visible:
- a deterministic engine with LLM fallbacks;
- strict-schema LLM calls;
- PII redaction before memory writes;
- a replay simulator that generates the chart with a mocked LLM;
- a small test suite run in CI;
- a service-health and observability panel;
- graceful degradation you can demonstrate.

Each is a half-day or less for Claude Code.

### Cited Findings
- Groq strict structured outputs guarantee schema-valid JSON on gpt-oss models, but not semantic correctness. Groq recommends fallback values. — [Groq structured outputs](https://console.groq.com/docs/structured-outputs)
- Groq returns `x-ratelimit-remaining-*` headers on each response and `retry-after` on 429s. — [Groq rate limits](https://console.groq.com/docs/rate-limits.md)
- Sarvam signals exhausted credits with HTTP 402, distinct from 429. — [Sarvam pricing docs](https://docs.sarvam.ai/api/pricing.md)
- Hindsight supports attaching custom metadata at retain time for per-user isolation and filtering, and has strictly isolated banks. — [Hindsight README](https://raw.githubusercontent.com/vectorize-io/hindsight/HEAD/README.md)
- Hackathon judging rubrics reward "clean, maintainable code" and a README or demo that clearly explains the solution. — [WeMakeDevs Cognee hackathon](https://archive.wemakedevs.org/hackathons/cognee)

### Inferences (ideas ranked by score per hour of effort)
1. **"Why did Sahay say that?" memory trace panel (Memory + UX).** Each spoken line shows the memory items recalled, the skill level chosen and the rule that fired. Cost: low, since the engine already knows this. This is the single best memory-visibility feature.
2. **Replay simulator with a mocked LLM (Technical + Memory).**
   - A seeded, deterministic run of a "synthetic Amma": a persona with error probabilities per step that drop with practice and with warnings.
   - 40 sessions with memory ON vs. OFF, producing the chart (prompts per task, wrong taps, time to recover when lost, sessions until Level 3).
   - Run it as a CLI command and as a test, with a fixed seed so the chart is reproducible.
   - Be honest in the README that it's a simulation.
3. **PII redaction before `retain` (Technical + Safety).**
   - Regex filters for OTPs (4-8 digit codes near "OTP"), UPI PINs, 10-digit phone numbers (store a hash or "known contact ID" instead), account numbers, IFSC and Aadhaar-like 12-digit numbers.
   - A unit test proves "PIN never reaches memory".
   - Show a redaction badge in the memory panel ("1 item redacted").
4. **Graceful-degradation ladder with a visible status bar (Technical).** Groq 120b → 20b → template lines; Sarvam STT → Groq Whisper → picture tiles; Sarvam TTS → pre-rendered MP3 → subtitles only. Demo it by flipping an "AI outage" toggle live. This directly addresses the organisers' "handle function calling errors" note.
5. **Strict JSON plus a semantic-validation layer** (section 2) with a tiny "LLM call log" (model, latency, retries, fallback used). Put screenshots of the logs in the README.
6. **Test suite (pytest) plus GitHub Actions CI badge.** Cover next-step correctness, wrong-tap correction, skill-level fading, PII redaction, safety rules (unknown number, amount spike, "PIN to receive"), and LLM-failure fallback with a mocked client. The CI badge in the README is a cheap credibility signal.
7. **Architecture diagram plus a "How Hindsight is used" table in the README.** Map each memory type (learning style, stumbles, people and words, routines, home base) to retain, recall and mental-model calls, with the bank and metadata scheme. This is required by the submission anyway.
8. **UX touches for non-readers (UX 15%):**
   - Big targets.
   - Pre-rendered warm Telugu voice.
   - Spotlight dimming.
   - Confetti on success.
   - Photo-first contacts.
   - A "repeat / slower" icon.
   - Hesitation detector.
   - Calm, non-red colours except for STOP.
   - English subtitles toggle for judges.
   - Optional: the grandson's recorded "Well done, Nani!" (a real recording, cheap, very emotional).
9. **Latency masking.** Play an "okay, let me show you" filler clip immediately after the mic press while STT and the LLM run.
10. **Consent and privacy screen in the family dashboard** ("what Sahay remembers, delete memory" button). Cheap, and it strengthens the impact and ethics story.
- **Avoid**: native Android, self-hosted ASR models, real payment integrations, multi-agent frameworks (extra tool-calling surface), and LLM-generated screens.

### Gaps
- No source quantifies how much tests, CI or observability move hackathon scores. These are reasoned recommendations based on the rubric wording ("clean, well-architected, functional, handles edge cases").

---

## 7. Risk rating of each planned component (PLAN.md / APP_CONTENTS.md) and safest scope for 4 days

### Takeaway
The core (simulated phone, deterministic tutor, finger overlay, Pillow picture cards, Hindsight memory with pre-seeded banks, replay chart, rule-based safety, Telegram alert) is **low-medium risk** and doable. The real risks are **external dependencies**:
- Telugu STT quality (mitigated by Sarvam, intent matching and picture fallback);
- Groq quota and model churn (qwen3-32b is gone; possibly 100 RPD);
- live TTS (mitigated by a pre-rendered voice pack);
- free hosting cold starts.

The vision stretch goal and the "family records a task" feature are high risk and should be cut or clearly labelled as stretch.

### Cited Findings
- Groq model shutdowns in 2026 (qwen3-32b, llama 3.x) and a possible 100 RPD per-model free cap. — [Groq changelog](https://console.groq.com/docs/changelog); [Groq rate limits](https://console.groq.com/docs/rate-limits.md); [Grizzly Peak Software](https://www.grizzlypeaksoftware.com/articles/p/groq-free-tier-in-2027-whats-left-after-a-year-of-cuts-veoij16h)
- Zero-shot Whisper-large-v3 Telugu CER of 75-103%. — [BuzzASR/telugu](https://huggingface.co/BuzzASR/telugu)
- Sarvam Saaras supports Telugu-English code-mixing, with ₹100 of free credits and HTTP 402 when credits are exhausted. — [Sarvam Telugu STT](https://www.sarvam.ai/apis/speech-to-text/telugu); [Sarvam pricing docs](https://docs.sarvam.ai/api/pricing.md)
- Render free tier: about 1-minute cold start after 15 minutes idle; filesystem wiped on spin-down. — [Render](https://render.com/articles/do-render-apps-sleep-or-have-cold-starts)
- Gemini 3 Flash grounding: no benchmark found, plus an anecdotal degradation report. Free-tier RPD may be as low as 20. — [Google AI forum](https://discuss.ai.google.dev/t/visual-grounding-capabilities-of-gemini-3-flash-degraded/114529); [Gemini forum](https://discuss.ai.google.dev/t/do-they-really-think-we-wouldnt-notice-a-92-free-tier-quota/111262)
- Hindsight retain uses LLM extraction per write, while mental-model reads use no LLM. — [Hindsight README](https://raw.githubusercontent.com/vectorize-io/hindsight/HEAD/README.md)

### Inferences: component risk table

| Component (plan ref) | Risk | Why | Safest scope / mitigation |
|---|---|---|---|
| Simulated phone + 4 apps (A1.4-7) | **Low-Med** | Pure React. Time sink if over-designed. | 4 apps, only the screens the 5 tasks need. Keep the Phone app's Favourites/Recents/Keypad tabs for the lost demo. |
| Finger + glowing circle + spotlight overlay (A1.8) | **Low** | Element IDs known, so it's CSS animation. | Overlays position from element IDs, never pixel guesses. |
| Deterministic tutor engine + task library (A4) | **Low** | Rules plus JSON. | Write the task JSON (steps, targets, mistakes, Telugu lines per level) on Day 1 with the Elder Experience lead. |
| Wrong-tap correction, hesitation detector, lost rescue, home base (A1.10, 16, 16b-d) | **Low-Med** | All observable in the simulator. Edge cases come from timers and state. | Lost detection = "screen != expected screen for goal" or no tap for 6-8 s. Unit-test it. |
| Groq LLM "brain" (A4) | **Med-High** | qwen3-32b dead, possible 100 RPD per org, gpt-oss tool-call bugs. | Strict JSON intent only. gpt-oss-120b → 20b → templates. Mocked in tests and simulator. Separate demo key. |
| Groq Whisper STT | **High** for Telugu | Zero-shot Telugu CER around 75-100%, wrong-language risk, 100 RPD. | Demote to fallback. Primary is Sarvam Saaras. Force `language=te`. |
| Sarvam Saaras STT | **Medium** | Best Telugu option, but no published Telugu WER. Credits can run out. | Intent mapping with confirmation, picture-tile fallback, top up credits, handle 402. |
| Sarvam Bulbul TTS | **Low-Med** (if pre-rendered) / **Med** (if live) | Network and credit dependence. | Pre-render all scripted lines to MP3. Live only for dynamic names and amounts, cached. |
| Browser TTS fallback | **Med-High** | Telugu voice on desktop Chrome unverified. | Test on the demo laptop. Otherwise use subtitles plus pre-rendered audio as the fallback. |
| Hindsight memory (A4, A2.2) | **Medium** | New API for the team. Retain is LLM-backed and maybe slow. Cloud credit is fine ($50 promo). | Retain asynchronously after each task. Recall at task start. Mental models for dashboard pages. Pre-seeded day1/day12/nomemory banks. |
| Memory ON/OFF + Day 1/Day 12 switches (A3.1-2) | **Low** | Bank switching. | Must-have. Build on Day 2, not Day 4. |
| Live memory panel (A3.3) | **Low** | The engine already knows what it used. | Must-have. Highest memory-score value per hour. |
| Replay simulator + chart (A3.4, section 10) | **Low-Med** | Pure Python plus a chart library, if the LLM is mocked. | Seeded, deterministic, mocked LLM. Never hit Groq or Hindsight 40 times live. Optionally retain to a "sim" bank offline to produce Day-12 state. |
| Picture-guide maker, simulated screens (section 4A) | **Low-Med** | Pillow drawing on known coordinates. Rendering React screens to images needs a screenshot step. | Easiest: capture static PNGs of each simulated screen once (or render cards in the browser as HTML/CSS overlays rather than Pillow). |
| Real-app screen library, 20 screenshots (section 4B) | **Low** | Manual labelling of boxes. | Keep to 2-3 tasks × 3-4 screens if time is short. One label JSON per screenshot. |
| Vision on user screenshot (section 4C, A3.6) | **High** | Unbenchmarked grounding, quota volatility. | Day 4 stretch only. Pre-tested screenshots. "Not sure" fallback. Not in the main demo. |
| Safety checker + STOP screen (section 6, A1.15) | **Low** | Rule-based on memory facts. | Keep rule-based; the LLM only phrases. Never feed scam SMS to a deciding LLM. |
| Telegram family alert (A2.9) | **Low** | Bot API sendMessage/sendPhoto is simple. | Create the bot and get the chat ID on Day 1. Pre-test on the demo phone. Make it async so failures don't block. |
| Family dashboard (A2.1-6) | **Low-Med** | Standard React pages. | Overview, Memory pages (mental models), Skills, Alerts, Teach Sahay. Cut Weekly digest and Settings unless ahead. |
| "Record a task" by family (A2.7) | **High** | New authoring flow plus generalisation. | Cut. Mention under future plans. |
| Hindi second language | **Medium** | Doubles the voice pack and QA. | Only after Telugu is perfect. A Hindi voice pack is cheap with Bulbul, but QA is the cost. |
| Hosting (Vercel + Render/Railway) | **Medium** | Render free tier has a ~1-min cold start and a wiped filesystem. CORS and HTTPS mic permission issues. | Deploy on Day 2 (not Day 3). Warm-up ping before judging. Consider a paid tier. Mic requires HTTPS, which Vercel provides. |
| Band AI Desktop requirement | **Unknown** | Unclear what "use" means. | Ask the organisers on Day 1 (already in plan section 16). |

**Recommended safest scope (MUST list for the 90-second demo):**
- Telugu voice in (Sarvam) with picture fallback.
- Pre-rendered Telugu voice out.
- Video-call task and send-money task, fully guided.
- Lost rescue in the Phone app.
- Day 1 vs. Day 12 vs. memory OFF.
- Live memory panel.
- Replay chart.
- Scam STOP plus a Telegram ping.
- Real-WhatsApp picture guide (pre-labelled).
- Family dashboard with mental-model pages.

Everything else is NICE/WILD. Scheduling notes:
- **Move "deploy online" and "pre-seed Day-12 bank" to Day 2.**
- Freeze features at the end of Day 3.
- Day 4 is only for rehearsal, the backup video, content and at most one stretch item.

### Gaps
- Hindsight Cloud latency and quota per call were not measured. Promo-credit consumption per retain/recall is unknown.
- Telegram Bot API limits and the Vercel/Railway free-tier specifics for late 2026 were not researched (believed low-risk).
- Whether Hindsight Cloud lets the team choose Groq as its internal LLM (it does for self-hosting via `HINDSIGHT_API_LLM_PROVIDER`), and whether that would draw on the same Groq quota, was not confirmed.
