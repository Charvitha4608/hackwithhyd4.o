# Learning Science and Elder / Low-Literacy UX for Sahay (an adaptive, memory-driven phone tutor)

Scope note: research conducted 16 Dec 2026. Several key PDFs (Medhi et al. 2011 TOCHI, Leung et al. 2012 TACCESS, Pradhan et al. 2020 TOCHI) could not be text-extracted in this session, so findings from them come from abstracts, publisher pages and search-result summaries. Where a figure could not be verified against the primary text, it is flagged. "Plan" below means PLAN.md / APP_CONTENTS.md in the hackathon folder.

---

## Q1. What does research say about scaffolding/fading, errorless learning, spaced retrieval, worked examples, show-then-do and mastery for older adults (incl. mild cognitive decline)? When should help be reduced or brought back?

### Takeaway
The strongest, most hackathon-friendly evidence points to: (a) contingent help, meaning more help immediately after failure and less after success, (b) preventing errors while a skill is new (errorless learning, especially for people with memory decline), (c) recalling a skill at expanding intervals (spaced retrieval), and (d) worked examples, i.e. watching the full procedure before doing it, which are more efficient than trial-and-error for older adults. Help should come back after time away because skills decay with disuse. The decay is gradual and partial, so the right response is a partial return of help, not a reset to Level 0.

### Cited Findings
**Contingent scaffolding and fading**
- The "contingent tutoring" rule (Wood, Wood & Middleton, 1978; restated in Wood & Wood, 1999, *Computers & Education*): when the learner is in trouble, give more help immediately and become more explicit if they stay stuck. When they succeed, "fade" by drawing back and leaving more responsibility to the learner. — [Wood & Wood 1999, "Help seeking, learning and contingent tutoring" (PDF)](https://www.tlu.ee/~kpata/haridustehnoloogiaTLU/tutoring.pdf); [LearnTechLib record](https://learntechlib.org/p/88204)
- Common shorthand for the rule: "When the learner is in trouble, give more information. When the learner is experiencing success, give less information." — [OSU scaffolding research summary (2017)](https://p12.ehe.osu.edu/files/2017/05/Research-Expo-May-2017-Scaffolding-final-final1.pdf)
- Caution: one commentator's re-analysis of the 1978 study argues that contingently tutored children did no better than children taught by demonstration or verbal instruction (Bayes factors favour the null). The original 1976 Wood, Bruner & Ross scaffolding paper had no comparison group. — [Carl Hendrick, "We Need to Talk About Scaffolding"](https://carlhendrick.substack.com/p/we-need-to-talk-about-scaffolding) (opinion/secondary analysis, not peer-reviewed)
- A 2026 AI-tutor study (CoMeT, arXiv Sept 2026, N=131 adults) raises help when the learner fails at a decision point and lowers it when the learner takes up the help. Learners often did not answer the tutor's questions, but fading still worked when their reply addressed the decision being supported. CoMeT gave away the full answer in 1 of 16 sessions, against 1 of 6 for a question-only tutor, and learners reported less frustration. — [Hou et al. 2026, arXiv:2609.22993](https://arxiv.org/abs/2609.22993) (preprint, coding domain, not older adults)

**Errorless learning (EL)**
- A review of EL for everyday tasks in dementia (de Werd et al., 2013, *Clinical Interventions in Aging*) concluded that, compared with errorful learning or no treatment, EL is more effective for teaching adults with dementia a variety of meaningful daily tasks. — [Dovepress / CIA](https://dovepress.com/errorless-learning-of-everyday-tasks-in-people-with-dementia-peer-reviewed-article-CIA)
- Contradicting evidence: a later multi-site RCT (REDALI-DEM) in Alzheimer's or mixed dementia found errorless and trial-and-error relearning equally effective for retraining daily-living tasks. — [Alzheimer's Research & Therapy 2017](https://alzres.biomedcentral.com/track/pdf/10.1186/s13195-017-0247-9); [trial protocol (PMC)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3166897/)
- A literature review of 16 studies on whether people with mild dementia can (re)learn technology found positive learning effects and better task performance in all of them, regardless of severity, intensity, setting or method. It called for more RCTs. — [International Psychogeriatrics review](https://www.cambridge.org/core/journals/international-psychogeriatrics/article/abs/are-people-with-mild-dementia-able-to-relearn-how-to-use-technology-a-literature-review/9C6392BB1077853E4E241E21B7D9528D)
- Spaced retrieval (prompted recall at increasing intervals) and "vanishing cues" (progressively removing hints) are both classed as errorless approaches. — [Dovepress / CIA review](https://dovepress.com/errorless-learning-of-everyday-tasks-in-people-with-dementia-peer-reviewed-article-CIA) (as summarised in search results)

**Spaced retrieval (SR)**
- SR teaches by repeated recall over gradually lengthening intervals. Early intervals are kept short so the person succeeds, intervals lengthen after each successful recall, and errors get immediate corrective feedback. Reviews conclude SR is effective for teaching people with dementia new information and behavioural strategies. One review counted 34 studies including 3 RCTs; this count comes from a search summary and was not verified against full text. — [Creighton et al. 2013, International Psychogeriatrics](https://resolve.cambridge.org/core/journals/international-psychogeriatrics/article/abs/literature-review-of-spacedretrieval-interventions-a-direct-memory-intervention-for-people-with-dementia/084A0C287F13F06E47EBEBD8A7C3D76D); [JSLHR meta-analysis 2014](https://pubs.asha.org/doi/10.1044/1092-4388(2013/12-0352))
- ASHA evidence-based recommendations: candidates for SR include people with mild-to-severe declarative memory impairment. Sessions are at least weekly, "or more frequently depending on the nature of the association being learned." Gains tend to persist for weeks or months, especially with booster/maintenance sessions. — [ASHA Evidence Map: Spaced-Retrieval Training](https://apps.asha.org/EvidenceMaps/Articles/ArticleSummary/d1982e30-ffe9-42d4-bbef-880b2a299df9)

**Worked examples / show-then-do**
- van Gerven, Paas, van Merrienboer & Schmidt (2002, *Learning and Instruction*, N=54): for older adults, studying worked examples was more efficient than solving conventional problems, giving comparable performance with less training time and lower cognitive load. The rationale is that age-related working-memory decline makes problem-solving practice costly. — [Maastricht University PDF](https://cris.maastrichtuniversity.nl/files/73011680/merrienboer_2002_cognitive_load_theory_and_aging.pdf)
- Follow-ups by the same group, from abstracts surfaced in search and not individually verified: multimedia worked examples were the most efficient format for both age groups (2003, *Br J Educ Psychol*), and bimodal (audio+visual) training produced lower cognitive load than unimodal (2006, *Applied Cognitive Psychology*, 40 young + 40 old). — [Maastricht CRIS record](https://cris.maastrichtuniversity.nl/en/publications/cognitive-load-theory-and-aging-effects-of-worked-examples-on-tra)
- Medhi & Toyama (2007, ICTD, 35 non-literate slum residents, Bangalore): "full-context video", meaning a dramatisation of someone using the application plus a UI tutorial, "dramatically improved task completion" on a job-search task. They also found users feared and distrusted the technology and lacked a model of what it could do. — [Microsoft Research](https://www.microsoft.com/en-us/research/?p=160563)

**Decay: when help should return**
- Skill-decay meta-analysis (Arthur, Bennett, Stanush & McNelly, 1998, *Human Performance*): performance loss grows with the non-practice interval, from about d = -0.1 immediately after training to about d = -1.4 after more than 365 days of non-use. — [PDF](https://Www.Gwern.net/doc/psychology/spaced-repetition/1998-arthur.pdf)
- A 2025 *Psychological Bulletin* meta-analysis of procedural skill retention estimated that half of the initial training gains in accuracy are lost after about 6.5 months of non-use (about 13 months for speed). — [PubMed 40455501](https://pubmed.ncbi.nlm.nih.gov/40455501/)
- Computer-training studies in MCI note that cognition is a "rate limiter" for initial learning of technology tasks. — search summary of an MCI functional-skills RCT; primary URL not confirmed, so treat as background only.

### Inferences
- Sahay's Level 0 to 3 ladder is a textbook fading design. To be evidence-aligned it also needs the other half of the contingent rule: help must go up immediately within a session when she fails, not only down across sessions.
- Errorless learning is the right default for new and high-stakes steps (money, PIN screens), especially for users with memory decline. Evidence that EL beats trial-and-error is mixed (REDALI-DEM), but no study found it harmful, and it fits the fear and dignity findings in Q5. A simulator can enforce it cheaply by absorbing taps outside the spotlight at Level 0.
- "Show me first" is supported by worked-example research for older adults and by Medhi's full-context video for non-literate users. It deserves to be a memory-driven default for "likes to be shown first" learners rather than a NICE-to-have button.
- Help returning after a gap is supported in principle (decay grows with disuse), but the meta-analytic half-lives are in months for healthy adults. For a 12-day demo, Sahay needs a short, per-person, per-step half-life that grows with each independent success (see Q2). Bring back only one level of help, and only on decayed steps.

### Gaps
- No head-to-head trial was found of errorless vs trial-and-error smartphone training specifically in Indian older adults or non-literate adults.
- No study was found that gives an optimal spaced-retrieval interval schedule for phone skills. SR protocols in dementia use seconds-to-minutes intervals within a session, which differs from Sahay's day-scale schedule.
- Mastery-learning criteria (e.g. Bloom's mastery learning; the 0.95 mastery threshold often quoted for Cognitive Tutors) were not verified with sources in this session.
- The "savings" effect (relearning is faster than first learning) is classic memory research, but no source was retrieved here. Treat "help re-fades quickly after a gap" as a hypothesis.

---

## Q2. How do intelligent tutoring systems model learner knowledge (BKT, forgetting curves) in ways a hackathon can mimic with stored memories?

### Takeaway
Two tiny models cover almost everything Sahay needs. The first is Bayesian Knowledge Tracing: a per-skill probability of "knows it", updated after each attempt using guess/slip/learn rates. The second is a half-life forgetting curve: recall = 2^(-days since practice / half-life), with the half-life growing after each success. Both fit in a few numbers per step stored as memory, and both produce explainable "why did help change" messages for judges.

### Cited Findings
- Bayesian Knowledge Tracing (Corbett & Anderson, 1995, *User Modeling and User-Adapted Interaction* 4:253-278) models each skill with four parameters: initial knowledge P(L0), learning/transition P(T), guess P(G) (correct while unmastered) and slip P(S) (wrong while mastered). The knowledge estimate is updated after every opportunity. — [Wikipedia: BKT](https://en.wikipedia.org/wiki/Bayesian_knowledge_tracing); [Baker, Penn MOOT slides](https://learninganalytics.upenn.edu/MOOT/slides/W004V002.pdf)
- Suggested parameter bounds to keep BKT sensible: P(G) < 0.3 and P(S) < 0.1 (attributed to Corbett & Anderson 1995 in course slides, not verified in the original), or looser P(G), P(S) < 0.5 (Baker, Corbett & Aleven 2008). One source cites the original paper as 1994. — [Penn MOOT slides](https://learninganalytics.upenn.edu/MOOT/slides/W004V002.pdf); [arXiv 1803.05926](https://arxiv.org/pdf/1803.05926)
- Half-Life Regression (Settles & Meeder, ACL 2016, Duolingo) models recall probability as p = 2^(-Δ/h), where Δ is the time since last practice and h is the learner's memory half-life for that item. h is itself 2^(weighted features of the practice history, e.g. counts of correct/incorrect). — [ACL 2016 paper](https://preview.aclanthology.org/fix_video/P16-1174.pdf); [Zaidi et al. 2020](https://www.cl.cam.ac.uk/~apc38/pubs/zaidi_et-al_2020.pdf)
- Duolingo reports HLR's error rate is nearly half that of the Leitner system it replaced. Leitner is the simple "move the card to a longer interval box on success, back to the first box on failure" method. — [Duolingo blog](https://blog.duolingo.com/how-we-learn-how-you-learn)
- ITS learning curves (CMU DataShop): plot error rate (or assistance) against the learner's practice-opportunity count for each "knowledge component" (KC). A smooth declining curve means the skill model is right. A flat or high curve suggests a KC is mis-specified, e.g. one "skill" is really two different steps and should be split. — [DataShop case study, Koedinger geometry](https://pslcdatashop.web.cmu.edu/about/case-studies/koedinger-geometry-script-for-web.htm)

### Inferences
- **Model per step, not per task.** In ITS terms each step type (e.g. "find contact photo", "press green video button", "enter amount") is a knowledge component. Store mastery per step and derive the task's Level 0 to 3 from the steps. This lets "skip mastered step cards" and "warn on her usual mistake" come from one model. The plan partly has this ("steps she has already mastered are skipped"), but its levels are per task.
- **BKT-lite update rule (design suggestion; numbers are tunable, not from research):** per step keep p_known (start around 0.1-0.2). Correct with no prompt: raise it strongly. Correct after a hint: raise it slightly, because a prompted success is weak evidence (the guess parameter). Wrong tap: lower it. Map to levels with thresholds, e.g. <0.4 = L0, <0.7 = L1, <0.9 = L2, else L3.
- **Forgetting-lite (Leitner/HLR):** per step keep last_practiced and half_life_days. Start the half-life at about 1 day, double it after each unprompted success and halve it after failure. At session start, compute recall = 2^(-days_since / half_life). Effective mastery = p_known x recall, so a long gap lowers the effective level on fragile steps while well-practised steps stay at L3. This is exactly "help partly returns after a long gap".
- **Hindsight memory mapping:** each of these numbers can be written as a short natural-language memory ("Step 'tap green camera' of Video Call: mastered, half-life 8 days, last done 12 Dec") plus structured metadata. That makes the model inspectable on the family dashboard and in the live memory panel, which helps the 25% memory criterion.
- **Explainability for judges:** every help-level change can be narrated from the model: "Help increased: 19 days since she last sent money; her half-life for 'enter amount' is 6 days."

### Gaps
- No published BKT/HLR parameters exist for older-adult smartphone tasks. All thresholds will be hand-tuned.
- No evidence was found on whether older adults' forgetting half-lives for UI procedures differ systematically from younger adults'.

---

## Q3. Design guidelines for non-literate/low-literate users and for older adults (touch targets, motor slips, speech, reassurance, fear of "breaking" the phone)

### Takeaway
For non-literate users: no text, voice plus photos/graphics, almost no hierarchy, no scrolling, numbers are okay, and a consistent always-available help. Medhi's India studies show that hierarchy navigation is hard even in text-free UIs and correlates with education. For older adults: much larger targets than platform minimums (about 19 mm recommended in one study, against about 9 mm platform minimums), no time limits, no unexpected context changes, a visible "where am I / home" cue, error prevention and review before financial actions, and active reassurance, since fear is the top reported barrier.

### Cited Findings
**Low-literate / non-literate users (India)**
- Medhi, Sagar & Toyama (2007, *Information Technologies & International Development*) built "text-free UIs" through ethnography with illiterate domestic workers in three Bangalore slums. Key elements: graphics and photographs instead of text, voice in place of text, and a consistent help system, which they flagged as previously overlooked. Text-free designs were "strongly preferred" over text-based interfaces. — [Microsoft Research](https://www.microsoft.com/en-us/research/?p=160568); [paper PDF (MIT OCW)](https://ocw.mit.edu/courses/mas-965-nextlab-i-designing-mobile-technologies-for-the-next-billion-users-fall-2008/8ccecb3eacd514b7ea0255f5158de907_MITMAS_965F08_medhi2007.pdf)
- Medhi et al. (2011, *ACM TOCHI*), studies with more than 70 subjects in India: textual interfaces were unusable by first-time low-literacy users. For mobile banking, task completion was highest with a graphical interface; conditions compared were text, spoken dialog, graphical/rich multimedia and live operator. — [TOCHI paper PDF (Microsoft)](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/ToCHI2711_Medhi.pdf) (abstract-level; full numbers not extracted)
- Medhi Thies et al. (CHI 2013, 60 participants from low-income communities in India): textual literacy correlates with Raven's Progressive Matrices scores, and both predict performance navigating UI hierarchies, even when the UI is text-free. — [Microsoft Research](https://www.microsoft.com/en-us/research/?p=164235)
- In Medhi's studies participants performed best on a single-page list where all items were visible at once; the hierarchy UI needed more explanation of "nesting". Her design-principles summary lists full-context video, minimal hierarchy, voice feedback, numeric cues and no scrolling. — [Medhi design principles slides (Microsoft)](https://microsoft.com/en-us/research/wp-content/uploads/2016/10/medhi-design-june18.pdf); [Medhi Thies 2015 survey monograph](https://courses.cs.washington.edu/courses/cse490c/18au/readings/medhi-thies-2015.pdf) (via search summary)
- A CHI 2009 study compared mobile money-transfer UIs for non-literate and semi-literate users (directly relevant to "send money"). — [Medhi et al. CHI 2009 PDF](https://microsoft.com/en-us/research/wp-content/uploads/2016/02/medhi_chi2009.pdf) (not read in detail)

**Older adults: touch and motor**
- Jin, Plocher & Kiff (2007, UAHCI), participants over 53: reaction time fell as button size and spacing increased. They recommended buttons of 19.05 mm, with about 6 mm gaps reported in secondary sources. The ANSI/HFES 100-2007 minimum is 9.5 mm with a 3.2 mm gap. — [Springer record](https://www.springerprofessional.de/en/touch-screen-user-interfaces-for-older-adults-button-size-and-sp/2824982); [Maynooth secondary summary](https://mural.maynoothuniversity.ie/6045/1/PS-Target-Spacing.pdf)
- Platform minimums: Android 48x48 dp (about 9 mm) with at least 8 dp between targets. iOS 44x44 pt. WCAG 2.5.5 (AAA) 44x44 CSS px and 2.5.8 (AA) 24x24 CSS px. — [Google Android Accessibility Help](https://support.google.com/accessibility/android/answer/7101858); [Adrian Roselli on WCAG 2.5.5](https://adrianroselli.com/2019/06/target-size-and-2-5-5.html)

**Older adults: W3C WAI guidance (page current as of 1 Jan 2018)**
- Let users turn off, adjust or extend time limits (WCAG 2.2.1). Avoid unrequested context changes (3.2.1, 3.2.5). Keep repeated navigation in the same order and use consistent labels (3.2.3, 3.2.4). Show the user's location and provide a home link (2.4.8). — [W3C WAI: Developing Websites for Older People](https://www.w3.org/WAI/older-users/developing/)
- Don't use colour as the only means of conveying information (1.4.1). Keep non-speech sounds at least 20 dB quieter than speech (G56). Audio should play only on request or stop within 3 s (G60/G171). Moving/blinking content must be pausable (2.2.2). — [W3C WAI](https://www.w3.org/WAI/older-users/developing/)
- Error prevention: identify and describe errors, suggest corrections, and let users review/correct before legal or financial submissions (3.3.1, 3.3.3, 3.3.4). Warn before irreversible actions. Offer context-sensitive help (3.3.5). — [W3C WAI](https://www.w3.org/WAI/older-users/developing/)

**Fear, anxiety and how older adults want to learn**
- Fear is the most prominent barrier: digital educators in Ireland named fear as the main obstacle for older learners, raised in 25 of 34 interviews. — [arXiv 2502.10166 (2025)](https://arxiv.org/pdf/2502.10166)
- Older adults report fear of complexity, physical limitations and security concerns as challenges (Malaysia, 26 older adults). — [PMC12352645](https://pmc.ncbi.nlm.nih.gov/articles/PMC12352645)
- Leung et al. (2012, *ACM TACCESS*; survey of 131 respondents aged 20-65+, plus a field study of 6 adults aged 50+): older adults want to learn to perform task steps and prefer manuals, whereas younger adults prefer trial-and-error. Contradicted by a separate small 2012 CHI study (6 participants) where trial-and-error was most preferred, then the manual. — [Leung et al. 2012 PDF](https://www.cs.ubc.ca/labs/edapt/papers/leung2012.pdf); [UBC 2010 tech report](https://www.cs.ubc.ca/tr/2010/tr-2010-13)
- Hands-on training appears to be the most helpful form of computer training for older adults (Lagana RCT, multi-ethnic older adults, significant gains in self-efficacy and attitudes). — [Ageing & Society RCT](https://cambridge.org/core/journals/ageing-and-society/article/enhancing-computer-selfefficacy-and-attitudes-in-multiethnic-older-adults-a-randomised-controlled-study/46A12E63E89D4D3B9517976E59CCCFAE)
- Guided, one-to-one learning formats are among older adults' preferred formats. — [Frontiers in Computer Science (2021/22)](https://www.frontiersin.org/articles/10.3389/fcomp.2021.803740/epub) (via search summary)

### Inferences
- **UX rules for Sahay's simulated phone** (each cheap to apply):
  1. Primary targets on the simulated phone should be well above platform minimums. Aim for about 19 mm (Jin 2007) for the main action button at each step, and never below 48 px with 8 px gaps.
  2. Never rely on colour alone in spoken instructions. Say colour + shape + position + icon ("the green round button with the camera, bottom right"), as the plan already does. Make sure every colour cue has a matching shape or picture cue.
  3. No time limits anywhere. The 6-8 s freeze detector must offer help, not time out or advance.
  4. No hierarchy in Sahay's own UI: one screen, one action, no scrolling in picture guides (swipe cards are fine; avoid long lists). This also argues for the plan's "home base" idea.
  5. Always show "where am I" plus a home/family-photo button (WCAG 2.4.8 maps directly onto the plan's "Take me back" button).
  6. Financial steps: show a review screen in pictures (photo of payee + amount as large digits + "say his name to confirm") before Pay. This follows WCAG 3.3.4, and Medhi's "numeric cues" suggests digits are readable by many non-literate users.
  7. Numbers are the one "text" to keep: big step numbers on cards and digits for amounts.
- Fear is the main barrier, so the "nothing is broken" reassurance, an always-available undo/home button and a practice mode with fake money map directly onto the evidence. These are not just nice touches.
- Older adults' stated preference for manuals and step lists (Leung 2012) supports the Picture Guide strip as a "manual for people who cannot read".

### Gaps
- No quantitative study was found comparing photos vs icons vs illustrations for Indian non-literate older adults. Medhi used "graphics and photographs", but the relative benefit was not extracted.
- No source was found that names fear of "breaking the phone" as a distinct theme, though fear of complexity and fear in general are well documented.
- No study was found on motor-slip rates (adjacent-target mis-taps) for older adults on phones beyond target-size effects; Findlater et al. CHI 2013 was surfaced but not read.

---

## Q4. What makes voice assistants work or fail for older adults (pace, confirmation, repetition, tone, dialect/code-mixing such as Telugu-English)?

### Takeaway
Older adults find voice easier than screens, but voice assistants fail them through recognition errors, rigid command phrasing and opaque failures. Slowing synthetic speech does not reliably help and has hurt comprehension in some studies; fast speech hurts older listeners more. Telugu-English is among the most code-mixed Indian language pairs, and code-switched speech breaks monolingual recognisers. So Sahay should confirm what it heard with a picture, accept her mixed words and use pauses rather than drawn-out speech.

### Cited Findings
- Pradhan, Lazar & Findlater (2020, *ACM TOCHI* 27(4), Best Paper): in a 3-week Echo Dot deployment with 7 older adults with low technology use, most found the voice interface easier than traditional computers and smartphones. Accessibility and trustworthiness must improve before such devices can serve as memory support. — [Paper PDF (UMD)](https://thatlab.umd.edu/papers/2020_UseOf.pdf); [NSF PAR](https://par.nsf.gov/servlets/purl/10356711)
- A 2024 study citing that work reports that older adults' adoption and sustained use of voice assistants is impeded by AI failures and errors, and that assistants struggle with input outside scripted formats. Older adults prefer natural conversational phrasing. — [arXiv 2403.02421, "Situated Understanding of Errors in Older Adults' Interactions with Voice Assistants"](https://arxiv.org/html/2403.02421v3)
- Older adults repair voice breakdowns by rephrasing, repeating or seeking clarification. — [arXiv 2510.06690 (2025)](https://arxiv.org/html/2510.06690v1) (via search summary)
- Smart speakers serve older adults as both assistive and social technology, and adoption succeeds when learning happens in a formal, communal setting (Hanley & Azenkot, 4 interviews). — [arXiv 2111.01210](https://arxiv.org/abs/2111.01210)
- Speech rate: in a 2007 *Human Factors* study of synthetic speech (Roring, Hines & Charness), slower rates worsened word identification for all age groups. Context helped but did not close the age gap. — [Weill Cornell record](https://vivo.weill.cornell.edu/display/pubid17315840) (via search summary)
- A Festival-synthesiser study (Wolters et al., 2007) compared 210 vs 150 wpm. Older adults did significantly worse at the slower rate, and the authors could only speculate why. — [ISCA 2007 PDF](https://kjt.stir.ac.uk//~kjt/research/match/resources/documents/isca07-wolters.pdf) (via search summary)
- A UCF dissertation found younger adults beat older adults at a slow 127 wpm, but both groups performed similarly at a medium 188 wpm. — [UCF STARS](https://stars.library.ucf.edu/etd/1813)
- Faster (time-compressed) speech reduces recognition more for older than younger adults. — [PubMed 16029090](https://pubmed.ncbi.nlm.nih.gov/16029090) (search-summary attribution; verify)
- Code-mixing: among Indian language pairs in Microsoft's code-switching benchmark, Telugu-English had the highest Code Mixing Index. — [arXiv 2006.00782](https://arxiv.org/pdf/2006.00782). Code-switched speech typically breaks monolingual ASR — [arXiv 2011.02132](https://ar5iv.labs.arxiv.org/html/2011.02132). Mixed-language transcripts lack standard spelling, creating homophones that confuse recognisers (Telugu studied) — [arXiv 2410.14709](https://arxiv.org/html/2410.14709v1)
- Elderspeak ("baby talk": slow, sing-song, "dear", collective "we") doubled the probability of resistiveness to care in nursing-home residents with dementia: 0.55 vs 0.26 with normal talk (Williams et al., 2009; 80 care episodes, 20 residents). — [PMC](https://pmc.ncbi.nlm.nih.gov/articles/pmid/18591210); [SAGE](https://journals.sagepub.com/doi/10.1177/1533317508318472)

### Inferences
- **Pace via pauses and chunking, not slow TTS.** The plan's "slower" helper button should add pauses between instruction chunks, say one action per utterance, and repeat the key noun ("the green button ... green"). Avoid simply lowering the TTS rate, which can degrade synthetic speech. Store her preferred pause length as a memory ("How Amma learns: needs pauses between steps").
- **Confirm with pictures, not words.** After speech recognition, show the photo of the person or the app being acted on ("Chinna? [photo]") with a big tick/cross. This is far more robust for a non-literate user than reading back a transcript, and it cheaply guards against code-mix ASR errors.
- **Her-words lexicon as an ASR repair layer.** Store her code-mixed phrases ("video call", "green app", "phone pay", "chinna", "pension money") as aliases in memory, and feed them to the intent prompt and/or Whisper's prompt/vocabulary hint. Each misrecognition she repairs becomes a new alias, which is a visible "agent improves over time" signal (fewer clarification questions per request).
- **Adult register, no elderspeak** (also Q5): normal adult phrasing in Telugu, respectful forms, no diminutives, no sing-song praise.
- **Repetition on demand is safe; unprompted repetition is not.** The "repeat" button should replay exactly the same sentence (same audio), and only rephrase on the second request.

### Gaps
- No study was found on Telugu (or Indian-language) TTS speech rates for older listeners, and no word-error-rate figures were found for Telugu-English ASR on elderly speakers. Both should be tested by the QA lead with real grandparents.
- Pradhan et al. 2020's specific findings on timeouts and command recall could not be extracted from the PDF in this session.
- No India-specific study of older adults using voice assistants was found.

---

## Q5. What emotional and motivational factors matter (confidence, dignity, not being patronised, praise, family involvement)?

### Takeaway
Self-efficacy and anxiety are the central levers. Hands-on, successful experiences raise confidence and lower anxiety. Patronising "elderspeak" provokes resistance, and ageist self-stereotypes reduce willingness to learn. Family members are the default helpers, but they tend to "fix it" rather than teach and get frustrated. Sahay can position itself as the patient teacher and turn family into cheerleaders.

### Cited Findings
- Self-efficacy and technology anxiety are both central to older adults' smartphone adoption, and self-efficacy and subjective norms significantly affect technology anxiety (SEM, N=244, 2023). — [Humanities & Social Sciences Communications (Nature), 2023](https://nature.com/articles/s41599-023-02221-9.pdf)
- Training raises older adults' computer self-efficacy and attitudes (Lagana RCT). Exposure and experience reliably improve attitudes and self-efficacy and decrease anxiety (Wild et al., longitudinal). — [Ageing & Society RCT](https://cambridge.org/core/journals/ageing-and-society/article/enhancing-computer-selfefficacy-and-attitudes-in-multiethnic-older-adults-a-randomised-controlled-study/46A12E63E89D4D3B9517976E59CCCFAE); [PMC3483565](https://pmc.ncbi.nlm.nih.gov/articles/PMC3483565) (via search summary)
- In low-income older adults in Singapore, internalised ageist stereotypes of being "less worthy learners", and seeing smartphones as belonging to the "privileged other", reduced self-efficacy and interest in learning. — [PMC11082736](https://pmc.ncbi.nlm.nih.gov/articles/PMC11082736)
- Elderspeak doubled resistiveness to care (0.55 vs 0.26). — [Williams et al. 2009, PMC](https://pmc.ncbi.nlm.nih.gov/articles/pmid/18591210)
- Family: older patients repeatedly said they call grandchildren and adult children for tech help, but family members struggled to explain simple tasks and were frustrated by the slow teaching (JMIR Aging 2019, 24 participants). — [JMIR Aging 2019](https://aging.jmir.org/2019/1/e13713/PDF)
- Grandchildren tend to fix the specific problem rather than teach. Only 7% of older people went to grandchildren first, and some avoided asking for help to avoid conflict or protect relationships (Australian study). — [The Conversation via phys.org, 2020](https://phys.org/news/2020-01-seniors-struggle-technology-kids-wont.pdf)
- "There is a big difference between getting help and learning" (Malmo University researcher on family and older people's digital skills). — [Malmo University](https://mau.se/en/news/family-is-important-for-older-peoples-digital-skills)
- Peer-to-peer community learning, "super-users" and recall tools helped sustained smartphone use (7-person living lab). — [PMC8241932](https://pmc.ncbi.nlm.nih.gov/articles/PMC8241932)
- Non-literate first-time users feared and distrusted the technology and did not understand how information gets into the computer. — [Medhi & Toyama 2007](https://www.microsoft.com/en-us/research/?p=160563)

### Inferences
- **Mastery experiences are the confidence engine.** Design each session so it ends with something she did herself, even if only the last step. Record "proud moments" in memory and replay them ("Last week you video-called chinna by yourself"). This is the self-efficacy lever in a memory feature.
- **Dignity rules:** adult language. Praise specifics, not the person ("You found the camera button yourself" rather than "Good girl"). Blame the design for errors ("These two buttons are too close together; anyone would mix them up"). Never say "wrong". Praise itself should fade with skill level (at Level 3 she gets only a short end-of-task cheer), because constant praise for mastered steps reads as patronising.
- **Family as cheerleaders, not fixers:** the dashboard should tell family what to praise and which one step to practise together, rather than inviting them to take the phone and do it. The plan's recorded family praise plays to this.
- **Private failure, public success:** stumbles stay on the family dashboard only if she consents (the plan has consent for alerts). Successes are what get shared to family Telegram. This protects against the "avoid asking to avoid conflict" dynamic.

### Gaps
- No studies were found on Indian or Telugu-speaking older adults' attitudes to being taught by an AI vs family, or on culturally appropriate praise forms in Telugu. The Elder Experience Lead's interviews should cover this.
- No direct evidence was found on whether AI praise improves older adults' persistence (as opposed to human praise).

---

## Q6. What specific, measurable "learning curve" metrics could Sahay show to prove improvement?

### Takeaway
Use ITS-standard learning curves: error rate or assistance plotted against practice opportunity for each step, plus a retention-after-gap measure. Show both learner-side improvement (she needs less help) and agent-side improvement (Sahay predicts her mistakes and understands her words better). The latter speaks directly to the judging question "does the agent clearly improve over time?"

### Cited Findings
- DataShop learning curves plot error rate against practice opportunities per knowledge component. Persistently high or flat curves indicate difficulty or a mis-specified skill, and an opportunity cutoff (e.g. 12) smooths curves. — [DataShop case study](https://pslcdatashop.web.cmu.edu/about/case-studies/koedinger-geometry-script-for-web.htm)
- Skill-decay research measures retention as performance after a non-practice interval and finds larger loss with longer intervals. — [Arthur et al. 1998](https://Www.Gwern.net/doc/psychology/spaced-repetition/1998-arthur.pdf); [Psych Bulletin 2025](https://pubmed.ncbi.nlm.nih.gov/40455501/)
- Spaced-retrieval research reports durability of gains weeks or months after training, especially with boosters. — [ASHA Evidence Map](https://apps.asha.org/EvidenceMaps/Articles/ArticleSummary/d1982e30-ffe9-42d4-bbef-880b2a299df9)
- HLR predicts recall probability at a given delay and is evaluated by how well it predicts actual recall. — [Settles & Meeder 2016](https://preview.aclanthology.org/fix_video/P16-1174.pdf)

### Inferences
Recommended metric set (all computable from the simulator's tap/event log):

| Metric | Definition | Why it convinces |
|---|---|---|
| Assistance per step-opportunity (learning curve) | Prompts given (voice hint = 1, finger/spotlight = 2, ghost demo = 3, "do it for me" = 4) per step attempt, plotted against the opportunity number | The ITS-standard curve; should slope down per step |
| Error rate per opportunity | Wrong taps / step attempts against opportunity number | Classic DataShop curve |
| Unprompted first-try success | % of steps completed correctly before any hint | Direct measure of independence |
| Hesitation time | Seconds from step start to first tap | Older-adult-friendly fluency measure; should drop |
| Sessions to Level 3 | Number of sessions until a task reaches independent | "Time to independence", already in the plan |
| Retention after gap | Unprompted success on first attempt after 7 or more (simulated) days without practice, plus sessions needed to regain the prior level | Shows memory handles forgetting and that relearning is fast |
| Warning hit-rate (agent-side) | % of pre-emptive warnings followed by the slip being avoided; % of her actual slips that Sahay predicted in advance | Shows the agent got better at predicting her |
| Understood-first-time rate (agent-side) | % of her requests resolved without a clarification question | Grows as the her-words lexicon grows |
| Lost-recovery time | Seconds from an unexpected screen change to back on the home base | Already in the plan as an extra chart line |
| Stumbles retired | Count of known mistakes not repeated for N warned opportunities | Visible "memory paid off" event |

- **Honesty caution for the chart:** a simulated grandmother's improvement only shows the policy, because the simulated learner's learning rule is chosen by the team. "Memory OFF gives more prompts" is true by construction. To be convincing, (a) also chart agent-side metrics (warning hit-rate, understood-first-time) that depend on memory content, not just the policy; and (b) if possible, run a tiny real pilot (2-3 grandparents x 3 short sessions on the simulator during Day 2-3 interviews) and report unprompted first-try success even if N is tiny. Label simulated vs real clearly.

### Gaps
- No published benchmark values were found for older adults' smartphone-task learning curves (e.g. typical number of sessions to independence).
- The assistance-weighting scheme above (1-4) is a design suggestion, not a validated scale.

---

## Q7. 8-12 specific feature ideas / design rules grounded in this research (new vs already in plan)

### Takeaway
The plan already has the right backbone: fading levels, mistake warnings, picture guides, lost-rescue, practice mode. The highest-value additions are (1) per-step mastery with a forgetting curve, so help partly returns after a gap; (2) principled within-session escalation and wait-time fading; (3) errorless "soft lock" for new and risky steps; (4) a stumble lifecycle that ends in a "stumble retired" event; and (5) agent-side improvement metrics. Each is half a day or less on a simulated phone and makes "the agent improves over time" visible.

### Cited Findings
- Contingent help (more after failure, less after success). — [Wood & Wood 1999](https://www.tlu.ee/~kpata/haridustehnoloogiaTLU/tutoring.pdf)
- Errorless learning is effective for daily tasks in dementia, though equivalence was found in one RCT. — [de Werd et al. 2013](https://dovepress.com/errorless-learning-of-everyday-tasks-in-people-with-dementia-peer-reviewed-article-CIA); [REDALI-DEM 2017](https://alzres.biomedcentral.com/track/pdf/10.1186/s13195-017-0247-9)
- Spaced retrieval at expanding intervals. — [Creighton et al. 2013](https://resolve.cambridge.org/core/journals/international-psychogeriatrics/article/abs/literature-review-of-spacedretrieval-interventions-a-direct-memory-intervention-for-people-with-dementia/084A0C287F13F06E47EBEBD8A7C3D76D)
- Worked examples are more efficient for older adults. — [van Gerven et al. 2002](https://cris.maastrichtuniversity.nl/files/73011680/merrienboer_2002_cognitive_load_theory_and_aging.pdf); full-context video for non-literate users — [Medhi & Toyama 2007](https://www.microsoft.com/en-us/research/?p=160563)
- BKT and half-life forgetting models. — [BKT](https://en.wikipedia.org/wiki/Bayesian_knowledge_tracing); [HLR](https://preview.aclanthology.org/fix_video/P16-1174.pdf)
- Elderspeak harms cooperation. — [Williams et al. 2009](https://pmc.ncbi.nlm.nih.gov/articles/pmid/18591210)
- Slower synthetic speech can hurt comprehension. — [Roring et al. 2007](https://vivo.weill.cornell.edu/display/pubid17315840)
- Telugu-English is heavily code-mixed and breaks monolingual ASR. — [arXiv 2006.00782](https://arxiv.org/pdf/2006.00782); [arXiv 2011.02132](https://ar5iv.labs.arxiv.org/html/2011.02132)
- Fear is the top barrier, and family tends to fix rather than teach. — [arXiv 2502.10166](https://arxiv.org/pdf/2502.10166); [phys.org 2020](https://phys.org/news/2020-01-seniors-struggle-technology-kids-wont.pdf)
- Learning curves per knowledge component. — [DataShop](https://pslcdatashop.web.cmu.edu/about/case-studies/koedinger-geometry-script-for-web.htm)
- WCAG older-user guidance: no time limits, location + home, review before financial submit. — [W3C WAI](https://www.w3.org/WAI/older-users/developing/)

### Inferences (the feature list)
Status key: **NEW** = not in plan. **EXTENDS** = builds on something in the plan with a research-grounded twist. **IN PLAN** = already there; research strengthens the case for it.

| # | Feature / rule | Research basis | Memory angle (what is stored/recalled) | What judges see in 10 s | Status | Effort |
|---|---|---|---|---|---|---|
| 1 | **Step-level mastery tracker (BKT-lite).** Each task step is its own skill with p_known. Prompted successes count less than unprompted ones. The task Level 0-3 is derived from its steps. Picture cards and voice guidance are generated only for non-mastered steps. | BKT (Corbett & Anderson 1995); KC learning curves (DataShop) | Per-step mastery memories: "Video call / tap camera: mastered (0.93)" | Live memory panel shows step bars filling; card strip shrinks from 6 to 2 for the right reason | EXTENDS (plan has per-task levels and "skip mastered steps") | about 3-4 h |
| 2 | **"A bit rusty": help partly returns after a gap.** Each step stores last_practiced and a half-life that doubles after each unprompted success. At session start, recall = 2^(-days/half-life) lowers effective mastery on fragile steps only, by at most one level. Sahay says "It's been a while since you sent money; I'll show you just the amount step." | Skill decay (Arthur 1998; Psych Bull 2025); HLR/Leitner (Settles & Meeder 2016) | last_practiced, half_life per step; "Send money: rusty after 19 days" | Add a third time-travel position, "Day 40 after a 3-week trip": help returns on one step, then re-fades within a session | NEW | about 2-3 h |
| 3 | **Wait-time fading (progressive time delay).** The pause before Sahay offers a hint grows with level: L0 = hint immediately, L1 about 3 s, L2 about 7 s, L3 never (end cheer only). It resets to immediate after a wrong tap. This turns the hesitation detector into the actual fading mechanism. | Contingent tutoring; errorless "vanishing cues"; WCAG "no time limits" (help is offered, never forced) | Per-step wait time derived from mastery; "Amma usually needs about 5 s at the amount screen" | A visible countdown ring before the hint appears is longer on Day 12 than on Day 1 | EXTENDS (plan has a fixed 6-8 s hesitation detector, NICE) | about 1-2 h |
| 4 | **Within-session escalation ladder (contingent shift).** On a failure or long hesitation, climb one rung: spoken hint, then hint + finger/spotlight, then ghost demo of just this step, then "do it for me this once". After a success, drop one rung for the next step. Log the highest rung used per step; that is the assistance metric. | Wood et al. 1978 / Wood & Wood 1999 contingent rule; CoMeT 2026 escalate-on-failure | "Highest help needed" per step per session feeds BKT update and the learning curve | On Day 12 a wrong tap instantly brings the finger back for that one step, then it disappears again | EXTENDS (levels exist across sessions; within-session escalation is new) | about 2-3 h |
| 5 | **Errorless "soft lock" for new or risky steps.** At L0, and always on money/PIN steps, taps outside the spotlight are absorbed (nothing happens), with a gentle "this one" pulse on the target. The lock is removed once the step reaches L1. This prevents first-time errors from being rehearsed and removes the fear of "breaking" something. | Errorless learning in dementia (de Werd 2013; mixed evidence from REDALI-DEM 2017); fear as top barrier | Lock state per step comes from mastery. Stumbles that occur after unlock are logged as "Known Stumbles" | On Day 1 her stray tap on Recents does nothing; on Day 12 the lock is gone | NEW | about 1-2 h |
| 6 | **Show-then-do with backward fading.** For learners whose memory says "likes to be shown first", L0 automatically starts with a ghost-finger demo of the whole task (voice + visual, bimodal). On later sessions the ghost does steps 1 to N-1 and she does the last step, then the ghost does fewer and fewer steps from the end. She always finishes the task herself, which is a mastery experience. | Worked examples for older adults (van Gerven 2002; bimodal 2006); full-context video (Medhi & Toyama 2007); self-efficacy | Learner-style memory ("prefers demonstration") decides whether ghost demo is the default | Day 1: ghost demo, then she repeats. Day 5: ghost does half, she finishes | EXTENDS ("Show me first" ghost demo is NICE #11; memory-driven default and backward fading are new) | about 3-4 h |
| 7 | **Spaced-retrieval "quick check" picture game.** A 20-second, optional check on the home screen: show a picture card of a screen and ask "Where would you tap to video call chinna?" She taps the picture. It is scheduled at expanding intervals (1, 3, 7, 14 days), and timed before routine events (pension check before the 1st, a Sunday call). Success extends the interval; failure shortens it and shows the step card. | Spaced retrieval (Creighton 2013; ASHA); expanding intervals | Uses the same half-life per step as #2; routines memory decides timing | A card quiz appears on "Saturday" before the Sunday call, and her answer updates the step's half-life live | NEW | about 3 h (reuses picture-guide assets) |
| 8 | **Stumble lifecycle: warn, fade the warning, retire.** A known stumble triggers a pre-emptive warning only while its predicted slip probability is high. After N warned opportunities without the slip, the warning becomes a silent red-x on the card, then stops. Memory records "Stumble retired: no longer presses Recents." A relapse reactivates it. | Fading applied to warnings (contingent rule); agent-side prediction accuracy (learning-curve logic) | Known-stumble memories with counters (seen, warned, avoided) and status (active/fading/retired) | A dashboard badge "1 stumble retired this week"; a warning hit-rate line on the chart | EXTENDS (warnings are in the plan; the fade/retire lifecycle is new) | about 2 h |
| 9 | **Dignity voice rules (system-prompt and script rules).** Adult register, no elderspeak or diminutives. Praise the specific action. Blame the design for errors ("these two are too close together"). Never say "wrong". "Nothing is broken" reassurance after any unexpected screen. Praise fades with level, so L3 gets only a short end cheer. One action per sentence. | Elderspeak doubled resistiveness (Williams 2009); ageist self-stereotypes (Singapore study); fear as barrier | "How Amma learns" stores tone preferences (e.g. "calls herself slow, so reassure first") | Side-by-side subtitles: generic praise vs specific, design-blaming correction | EXTENDS (gentle corrections and "nothing is broken" are in plan; explicit no-elderspeak / blame-the-design rules are new) | about 1 h (prompt + script edits) |
| 10 | **Pause-based pacing remembered per person.** The "slower" button inserts pauses between chunks and repeats the key noun, rather than lowering the TTS rate. "Repeat" replays the identical audio first and rephrases only on the second press. The chosen pace persists in memory and is applied automatically next session. | Slower synthetic speech hurt identification (Roring 2007; Wolters 2007); faster speech harms older listeners more | "Needs 1.5 s pauses; prefers repeated colour word" | She pressed "slower" once on Day 1; on Day 3 Sahay starts at that pace without being asked | EXTENDS (slower/repeat buttons exist; pause-based method and persistence are new) | about 1-2 h |
| 11 | **Her-words lexicon + picture confirmation.** Each repaired misunderstanding adds a code-mixed alias ("video call", "green app", "phone pay", "chinna") to memory, and these are fed to intent parsing (and as a Whisper prompt hint). Every understood request is confirmed with a big photo of the person/app plus a tick or cross, never by reading text back. Track the understood-first-time rate. | Telugu-English high code-mixing; code-switch breaks monolingual ASR; text-free confirmation (Medhi 2007/2011) | "Her People and Words" grows with each repair | Day 1: "Did you mean...?" with 2 photos. Day 12: understood instantly; the understood-first-time line rises | EXTENDS ("Her People and Words" in plan; repair-driven growth, picture confirmation and metric are new) | about 2-3 h |
| 12 | **Agent-side learning chart plus a "teach, don't fix" family card.** The chart adds the ITS-standard metrics from Q6: assistance per opportunity, unprompted first-try success, retention after gap, warning hit-rate, understood-first-time. The family dashboard shows one "practise this together" step and one "praise her for this" moment, not a raw error list. | DataShop learning curves; family fixes rather than teaches (JMIR Aging 2019; phys.org 2020); self-efficacy | All the above memory counters; proud-moments memory | One chart that clearly separates "she improved" from "Sahay improved at predicting and understanding her" | EXTENDS (chart and dashboard in plan; agent-side metrics and teach-don't-fix framing are new) | about 3-4 h |

Already in the plan and strongly supported by research (keep, and cite in the pitch):
- **Practice mode with fake money** (APP_CONTENTS A1 #17, NICE): hands-on training is the most helpful format for older adults (Lagana RCT), and fear is the top barrier. Consider promoting it to MUST, since it is the safest mastery experience for the money task.
- **"I'm lost" rescue + Take-me-back button + home base memory:** maps directly onto WCAG 2.4.8 (show location + home link) and Medhi's minimal-hierarchy finding.
- **Picture Guide strip with big step numbers:** a "manual" for people who cannot read (older adults prefer manuals and step lists, Leung 2012). Numbers are a cue non-literate users can use (Medhi design principles). Keep cards single-screen, no scrolling.
- **Colour + shape + position in spoken instructions:** required by WCAG 1.4.1 (don't rely on colour alone).

Suggested demo narration that ties the research to memory (for the 25% criterion): "Sahay models each step like an intelligent tutoring system. It tracks how well she knows it, how fast she forgets it and which mistake she makes. Help fades as she masters a step, comes back a little after a long gap, and warnings retire once a mistake stops happening."

### Gaps
- The effort estimates assume the simulator already logs step-level events (start, tap target, wrong tap, hint shown). If it does not, add about 2 h of shared groundwork for features 1-4 and 8.
- None of the specific thresholds (mastery cut-offs, wait times of 3 s/7 s, half-life doubling, N opportunities to retire a stumble) come from research. They are tunable design defaults and should be labelled as such in the README.
- Evidence for errorless learning over trial-and-error is mixed (de Werd 2013 vs REDALI-DEM 2017). Pitch the soft lock as "prevents fear and first-time mistakes", not as proven to make learning faster.
