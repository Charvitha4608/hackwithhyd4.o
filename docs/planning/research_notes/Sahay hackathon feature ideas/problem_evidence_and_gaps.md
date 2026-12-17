# Elderly and low-literacy smartphone users in India (focus: Telugu states): problem evidence, existing solutions, gaps and feature ideas for Sahay

*Research compiled 16 Dec 2026. Data years are given for each item. "Inference" items are my reasoning, not sourced facts.*

## 1. How many elderly / low-literacy Indians (and AP/Telangana) own or use smartphones? What are digital literacy rates among 60+?

### Takeaway
The latest national data (NSS CMS:Telecom, Jan–Mar 2025) shows only about 42–45% of people aged 60+ have smartphone access. More than half rely wholly or partly on feature phones, and fewer than a quarter used the internet in the past 3 months. Urban NGO surveys (HelpAge 2024/2025) put real usage of online services (banking, health) at about 5%, with two-thirds of elders finding technology confusing. I found no 60+ smartphone figure specific to AP or Telangana. Both states have older-than-average populations, and Telangana's older cohorts have low literacy (about 30%).

### Cited Findings
**National survey data (NSS 80th round, Comprehensive Modular Survey: Telecom, Jan–Mar 2025):**
- Smartphone access is **44.7% for ages 60–69 and 42% for 70+**, against 57.9% for 50–59 and 88.6% for 18–49 (CMS:T 2025, analysed by Paul & Dey, 25 Sep 2026). — [Ideas for India](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens)
- **Over half of people 60+ rely exclusively or partly on basic/feature phones.** Only **about two in five people 60+ say they can use the internet** on any device. — [Ideas for India](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens)
- Among older people who do use the internet, **nearly 9 in 10 use it daily**. Adults 70+ have **about 65% lower adjusted odds of internet use** and about 52% lower odds of online banking than people aged 50–59. — [Ideas for India](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens)
- **Fewer than a quarter of people 60+ used the internet** in the 3 months before the survey, against about 60% of all Indians (CMS:T 2025; Data For India, 31 Aug 2026). — [Data For India](https://www.dataforindia.com/data-bytes/more-pre-teens-in-india-have-used-the-internet-than-people-in-their-40s/)
- 53.1% of adults 60+ "can perform online banking", against 71.4% of adults 18–49 (men 60+: 57%; women 60+: 46%). — [Ideas for India](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens). **Caution:** this figure is hard to reconcile with "<25% of 60+ use the internet" ([Data For India](https://www.dataforindia.com/data-bytes/more-pre-teens-in-india-have-used-the-internet-than-people-in-their-40s/)). It is probably measured on a restricted base, such as internet-capable people, but I could not verify the denominator.
- National benchmark, all adults 15+: 48.9% could do online banking transactions (men 60.5%, women 37%). — [PARI library, CMS:T 2025](https://ruralindiaonline.org/ml/library/resource/comprehensive-modular-survey-telecom-2025/)
- The CMS:T report warns that **state estimates rest on limited samples and can mislead** at sub-national level. — [PIB/MoSPI report PDF](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/may/doc2025529560001.pdf)
- Telangana ranked **above the national average on online banking** in CMS:T 2025. The article gives no exact figure and no age split. — [TelecomLive, 5 Jun 2025](https://telecomlive.in/web/2025/06/05/telangana-surpasses-national-average-in-online-banking-telecom-survey-reveals/)
- Full official report: [MoSPI NSS Report No. 593](https://www.mospi.gov.in/sites/default/files/publication_reports/CMST_report_m.pdf). State × age tables also exist as a dataset (28,632 rows covering phone type, internet use, digital skills, cybercrime reporting and online banking), but values were not visible online. — [Dataful CMS-T dataset](https://dataful.in/datasets/21446/)

**NGO surveys (urban):**
- **HelpAge India 2025** ("Understanding Intergenerational Dynamics & Perceptions on Ageing", released 13 Jun 2025): 5,798 respondents (30% aged 60+), urban SEC B/C households in 10 cities **including Hyderabad**.
  - Elders: **71% use basic phones, 41% have smartphones, 13% use the internet/social media, only 5% use online services such as banking or health apps, 14% use no digital tools.**
  - Barriers: **66% find technology confusing; 51% fear making errors.**
  - Source: [HelpAge India](https://www.helpageindia.org/news/helpage-india-report-calls-for-strengthening-intergenerational-bonds)
- **HelpAge India 2024** ("Ageing in India: Exploring Preparedness & Response to Care Challenges", 20 cities in 10 states): **59% of elders had no access to digital devices.** Only **about 1 in 5 can use digital devices comfortably**; the rest cannot use them at all or need continuous support. — [HelpAge 2024 salient findings PDF](https://helpageindia.org/wp-content/uploads/2024/06/NATIONAL-SALIENT-FINDINGS-HelpAge-India-Report-2024.pdf); [HelpAge 2024 media release PDF](https://helpageindia.org/wp-content/uploads/2024/06/MEDIA-RELEASE-HelpAge-India.pdf). Both figures come from search-result extracts; the PDFs returned 404 when fetched directly.
- **Agewell Foundation survey (dated: reported Sep 2017, n≈5,000):** 85.8% of older respondents were digitally/computer illiterate (76.5% of elderly men, **95% of elderly women**). 51% said there were hardly any places to learn, and 69.8% were interested in digital financial literacy. — [Business Standard (PTI), 2017](https://www.business-standard.com/article/pti-stories/digital-illiteracy-marginalising-elderly-survey-117092700568_1.html); [Agewell UN submission](https://social.un.org/ageing-working-group/documents/tenth/Inputs%20NGOs/AgewellFoundation_Subs_Education_training.pdf)

**Rural, low-literacy and Telugu-state context:**
- **Rural Karnataka (Mysore/Suttur, 2022, n=150 older adults):** digital literacy 11%, mobile phone ownership about 50%, very few smartphones. — [PMC8938771](https://pmc.ncbi.nlm.nih.gov/articles/PMC8938771)
- **Telangana (Census 2011, age-wise):** literacy rate **33.5% for ages 50–79 and 28.5% for 80+**, against about 93.5% for ages 10–15. Today's grandparents are mostly non-literate. — [MCR HRD Institute, Telangana](https://www.mcrhrdi.gov.in/OTPprob2018/week1/Literacy%20Rates%20by%20Age%20(Quick%20Analysis).pdf)
- **Ageing:** India's 60+ share rises from 10.1% (2021) to 15% (2036) to 20.8% (2050). Southern states, **including AP and Telangana, had a higher elderly share than the national average in 2021, and the gap widens by 2036.** — [UNFPA India Ageing Report 2023 (via The Hindu)](https://india.unfpa.org/en/news/india-ageing-elderly-make-20-population-2050-unfpa-report)
- **Telangana elderly share:** 11% (2021) rising to 17.1% (2036). — [Siasat, citing UNFPA](https://www.siasat.com/is-hyderabad-population-aging-heres-what-unfpa-report-says-2731616/amp)
- **AP NTR Bharosa social pensions** (old age, widow, disabled and others):
  - 63,61,380 pensioners were paid in Sept (year likely 2025) — [Deccan Chronicle](https://www.deccanchronicle.com/southern-states/andhra-pradesh/ap-releases-rs274652-cr-for-ntr-bharosa-pension-distribution-1900797)
  - 62,19,648 were paid in July 2026, and Rs 33,485 crore is earmarked for 2026-27 — [Deccan Chronicle](https://www.deccanchronicle.com/amp/southern-states/andhra-pradesh/andhra-pradesh-271179-crore-released-for-july-ntr-bharosa-pensions-1966908)
  - These counts indicate the size of the AP elderly and vulnerable population that Sahay could serve.

### Inferences
- Sahay's core user (non-literate Telugu grandparent with a smartphone) is a real but minority segment: about 42–45% of 60+ have smartphones, and literacy in these cohorts is about 30% in Telangana. Together that implies many millions of smartphone-owning but non-literate elders across AP and Telangana. I found no precise count; do not quote one.
- The gap between having a smartphone (about 41–45%) and actually using online services (about 5% in HelpAge 2025) is the strongest pitch number. Most elders who own a smartphone use it only for calls.
- Because over half of 60+ still use feature phones, a "real-world" pitch should mention a fallback such as printable picture cards or IVR. A smartphone-only tool cannot reach the majority.

### Gaps
- No 60+ smartphone or internet figure for AP or Telangana was found. CMS:T state × age tables exist on MoSPI/Dataful but could not be read: the PDF could not be parsed and no Python is available locally. LASI Wave 1 (2017–18) state fact sheets for AP and Telangana were not retrieved.
- No current (2020s) elderly literacy figure for AP was found. A projection-model result in search was unreliable and was dropped.
- A 2020 conference abstract claims "60% of 104 million older adults own a smartphone in India" ([Das & Sethi, PMC7740952](https://pmc.ncbi.nlm.nih.gov/articles/PMC7740952/)). This conflicts with CMS:T 2025 (about 42–45%) and is unsourced; do not use it.
- IAMAI/Kantar age-wise data and TRAI age-wise data were not found.

## 2. Which phone tasks do older Indians most want to do but struggle with?

### Takeaway
Family communication (WhatsApp, video calls) is the main reason older Indians use smartphones. The steepest drop-off is in money tasks (UPI, banking), followed by government/pension tasks such as the annual life certificate. Recurring pain points are confusing multi-step flows, English text, OTP timers and fear of mistakes. Pension tasks look different in AP: social pensions are handed over in cash at the doorstep, so "did my pension come?" there is not a bank-balance task.

### Cited Findings
**Communication:**
- A 2025 survey of 155 people aged 55+ found **WhatsApp, email and video calling meaningfully support family contact**; adoption is shaped by age, education and occupation. — [EconPapers (2025)](https://econpapers.repec.org/RePEc:bcp:journl:v:9:y:2025:issue-5:p:6484-6494)
- WhatsApp is the most widely used social platform in India, and **older users rely on it mainly for social interaction**. — [Springer, Discover Mental Health 2025](https://link.springer.com/article/10.1007/s44192-025-00277-4)
- **Rural older couples often share one smartphone.** Users fall into three groups: those who find it useful, practical-task-only users, and those who see it as disruptive. — [SAGE, Mobile Media & Communication 2025](https://journals.sagepub.com/doi/10.1177/20501579251378548)

**Payments:**
- **Navi Mumbai need assessment (Nambiar et al., 2026, n=40):**
  - **30% have difficulty with UPI.** UPI use: 17.5% regularly, 47.5% sometimes, 20% rarely, 15% never.
  - Biggest difficulties: **confusing steps (45%), fear of making mistakes (22.5%)**, online safety concerns (17.5%), needing someone to guide them (15%).
  - Source: [IRE Journals](https://www.irejournals.com/paperhtml/1725520/1725520.html)
- **Tamil Nadu (17 seniors, semi-structured interviews):** participants found the **UPI app too complex**, and some chose not to use it. — [Univ. of Jyväskylä thesis](https://jyx.jyu.fi/bitstreams/f3c47180-ce6a-4683-acf1-837486f1523b/download)
- **Kerala:** 71% of seniors preferred traditional transactions, and ATM use was the most common digital service. 25% are always willing to learn and **55% are willing to learn new technology "if needed"**. — [ResearchGate (Kerala study)](https://www.researchgate.net/publication/382028604_The_awareness_and_the_usage_of_digital_devices_among_senior_citizens-A_study_with_special_reference_to_Kerala_in_India)
- **HelpAge 2025:** only **5% of urban elders use online banking or health apps**. — [HelpAge India](https://www.helpageindia.org/news/helpage-india-report-calls-for-strengthening-intergenerational-bonds)
- **Barriers in India's digital public infrastructure (Aadhaar, UPI, DigiLocker) for older people:** small text, crowded screens, multiple authentication steps, **time-limited OTPs, English-dominant instructions**. The authors recommend multilingual voice guidance, fewer steps, **digital literacy organised around practical tasks** with repeated local sessions, and assisted access without handing over PINs. — [Ideas for India, Paul & Dey 2026](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens)

**Pensions and life certificates:**
- **Annual life certificate (central pensioners):** DoPPW's DLC Campaign 4.0 (1–30 Nov 2025, about 2,000 locations) generated **1.54 crore digital life certificates, over 91 lakh (about 60%) via face authentication** on a smartphone through the Jeevan Pramaan/AadhaarFaceRD route. — [PIB, DoPPW](https://pib.gov.in/PressReleasePage.aspx?PRID=2196906). **Conflicting figure:** about 1.91 crore certificates, of which about 1.16 crore by face authentication. — [Policy Edge](https://www.policyedge.in/p/india-expands-digital-pension-verification-through-face-authentication-and-assisted-service-networks)
- **Low self-service uptake in J&K:** only about 4,500 of 2.5 lakh pensioners there used the Jeevan Pramaan app. — [Greater Kashmir](https://m.greaterkashmir.com/article/govt-launches-digital-life-certificate-campaign-4-0-for-pensioners/449407/amp)
- **AP social pensions are paid in cash at the doorstep:**
  - Village/ward secretariat staff hand over NTR Bharosa pensions at the doorstep on the 1st of each month. — [The South First](https://thesouthfirst.com/news/andhra-pradesh-gets-ready-to-deliver-social-security-pensions-using-government-staff-leaving-volunteers-in-a-lurch)
  - Of about 62–63 lakh beneficiaries, **9.34 lakh NSAP pensioners get the central share through Aadhaar-linked bank accounts**, while about **53 lakh continue to get the full pension in cash at their doorstep**. — [Deccan Chronicle](https://www.deccanchronicle.com/southern-states/andhra-pradesh/934-lakh-pensioners-under-nsap-in-ap-1989720)

**Training evidence:**
- Indian pilot (Das & Sethi, 2020): **42 adults over 60** were trained in a **single session** on banking apps, bill payment, shopping and health apps. **70% could use the apps independently** afterwards. The authors recommend **follow-up sessions to increase retention**. — [PMC7740952](https://pmc.ncbi.nlm.nih.gov/articles/PMC7740952/)

### Inferences
- **Task priority for Sahay's demo:**
  1. Video call a grandchild on WhatsApp (highest motivation).
  2. Send money via UPI (highest difficulty, highest fraud risk).
  3. "Did my pension/money come?" (balance check or SMS reading).
  4. Annual life-certificate face authentication (high-stakes, once a year, so forgotten every time).
- **The life certificate is an ideal memory showcase.** It happens once a year, so the user forgets the steps each time. Sahay can recall last year's attempt (for example, "face scan failed twice in dim light; sit near the window") and pre-warn.
- **Localise "check pension" for AP.** For most AP social pensioners (about 53 lakh), the relevant help is: "the secretariat staff come on the 1st; nobody needs your OTP; if they didn't come, call X." A bank-balance check applies only to bank-credited pensions (NSAP central share, government service pensions).
- The 70% independent-after-one-session result, paired with "needs follow-up for retention", directly supports Sahay's fading-help-over-many-sessions model.

### Gaps
- No India data was found on elderly use of eSanjeevani, ABHA or DigiLocker specifically.
- Telangana's Aasara/Cheyutha pension delivery mechanism (bank, post office or cash) was not verified.
- No ranked survey of "tasks older Indians want to do" was found. The ranking above is inferred from multiple small studies.
- Studies of difficulties specific to face authentication (failed matches, lighting, Aadhaar mismatch) were not found.

## 3. Documented patterns and figures of digital fraud against senior citizens in India

### Takeaway
In 2025, **1,03,488 senior citizens reported financial cyber fraud losing ₹4,005 crore**, an average of about ₹3.9 lakh per complaint and roughly 4.8× the average for women complainants. Common patterns:
- "Digital arrest" by fake police/CBI/NIA officers (1.23 lakh cases and ₹1,935 crore in 2024, declining in 2025)
- fake KYC/bank calls that get victims to install screen-sharing apps
- fake pension or life-certificate "update" calls asking for OTPs

Only 8% of people aged 60+ know how to report cybercrime through the national portal.

### Cited Findings
**Losses and complaints:**
- **2025 (MHA written reply in Rajya Sabha by MoS Home Bandi Sanjay Kumar, reported Aug 2026):**
  - **1,03,488 senior citizens** reported financial cyber fraud complaints on NCRP, with losses of **₹4,005.12 crore**.
  - 4,63,114 women reported losses of ₹3,764.51 crore; the combined total is ₹7,769.63 crore.
  - Sources: [The CSR Journal](https://thecsrjournal.in/over-1-lakh-senior-citizens-4-63-lakh-women-reported-financial-cyber-fraud-complaints-2025/); [The News Mill, Aug 2026](https://thenewsmill.com/2026/08/over-1-lakh-senior-citizens-and-4-63-lakh-women-report-rs-7769-crore-cyber-fraud-in-2025/)
  - One outlet dates the reply 5 Aug 2025, which is inconsistent with full-year 2025 data; most say 5 Aug 2026.
- **NCRB does not separately maintain cybercrime data for senior citizens**, so recovery and conviction rates for elders are unknown. — [Newsreel Asia](https://newsreel.asia/articles/india-digital-economy-cyber-fraud-protection-senior-citizens)
- **2024, all victims:** Indians lost **₹22,845 crore** to cyber fraud, a 206% rise over the previous year. — [Scroll](https://scroll.in/latest/1084796/scroll_in). A secondary aggregator gives ₹22,845.73 crore and 36.37 lakh financial-fraud complaints. — [RiskAwareness](https://riskawareness.in/indias-cyber-fraud-crisis-escalates-36-lakh-cases-rs-22845-crore-lost-in-2024/)

**"Digital arrest":**
- **2024:** **1,23,672 cases, ₹1,935.51 crore lost**, up from 39,925 cases (₹91 crore) in 2022 and 60,676 in 2023. — [PIB, MHA](https://pib.gov.in/PressReleasePage.aspx?PRID=2114750); [Inc42](https://inc42.com/buzz/indians-lost-inr-1935-cr-to-digital-arrest-scams-in-2024-govt)
- **2025:** cases fell to **17,264, with losses of ₹644 crore**. ThePrint's I4C figure for 2024 is ₹1,918 crore. — [ThePrint](https://theprint.in/india/governance/after-465-spike-in-2024-mha-data-shows-digital-arrest-scams-are-on-a-decline-in-india/2857002)
- **Jan–Apr 2024 (I4C):** digital arrest ₹120.30 crore, **trading scams ₹1,420.48 crore**, investment scams ₹222.58 crore. About 46% of frauds were traced to operations in Myanmar, Laos and Cambodia. — [Business Standard](https://www.business-standard.com/india-news/indians-lose-over-rs-120-cr-in-digital-arrest-frauds-pm-modi-cautions-risk-124102800276_1.html)

**Telangana cases (2025):**
- An **85-year-old retired bank employee (Neredmet, Hyderabad)** was called by a fake NIA officer. His bank flagged the transaction, he reported on NCRP, and TGCSB **saved the full ₹85.20 lakh** (Aug 2025). — [Telangana Today](https://telanganatoday.com/tgcsb-saves-rs-85-20-lakh-from-digital-arrest-fraud-targeting-hyderabad-man)
- A **71-year-old Hyderabad man lost ₹1.92 crore** between 7 and 14 Nov 2025 to people posing as CBI officers. — [Shillong Times](https://theshillongtimes.com/2025/11/30/telangana-71-year-old-loses-rs-1-92-crore-to-digital-arrest-scam-three-arrested/)
- An **80-year-old doctor in Bhadradri Kothagudem** and his family were pressured for **three days** by fake CBI officials. The scam was **foiled when the family told their assistant**, who reported it on 23 Nov 2025. — [ThePrint](https://theprint.in/india/telangana-cyber-security-bureau-rescues-80-yr-old-doctor-family-from-digital-arrest/2791215/)
- TGCSB's standing message: **no genuine police/NIA/CBI/RBI official asks anyone to transfer money for "verification"**; call 1930. — [Telangana Today](https://telanganatoday.com/tgcsb-saves-rs-85-20-lakh-from-digital-arrest-fraud-targeting-hyderabad-man)

**Pensioner scams:**
- **Life-certificate "update" calls:** CPAO (Ministry of Finance) warns that fraudsters call pensioners to "update" their life certificate and ask for OTPs; CPAO never asks for details or OTPs. — [CPAO](https://cpao.nic.in/)
- The Pension Directorate/PCDA likewise **does not call pensioners for such updates**. — [Indian Coast Guard cyber advisory, Aug 2025](https://indiancoastguard.gov.in/Veteran/WriteReadData/News/202508051119102225236CYBERADVISORY.pdf)
- **SBI warned in Nov 2024** that fraudsters exploit the annual life-certificate rush to ask pensioners for OTPs. — [Business Today](https://www.businesstoday.in/personal-finance/retirement-planning/story/digital-life-certificates-sbi-issues-warning-before-annual-life-certificate-submission-deadline-452659-2024-11-05)
- Fraudsters **already know the pensioner's personal data**, which makes the call convincing. Suspicious calls can be reported on Chakshu (Sanchar Saathi). — [Digit](https://www.digit.in/news/general/scammers-new-targets-are-pensioners-what-is-pension-scam-how-to-protect-yourself-from-it.html)

**Screen-sharing and remote-access scams:**
- **RBI warned in Feb 2019** about digital banking fraud using **AnyDesk** as the attack channel. — [Wikipedia: AnyDesk](https://en.wikipedia.org/wiki/AnyDesk)
- NPCI also warned. The fraudster obtains a nine-digit access code from the victim's phone, then reads SMS/OTPs. — [Zee Business](https://zeebiz.com/india/news-after-rbi-upi-operator-ncpi-warns-about-anydesk-app-fraud-how-your-money-is-robbed-and-how-to-save-it-86540)
- A **Mumbai senior citizen lost ₹3.95 lakh in a KYC fraud after installing AnyDesk** (date not visible). — [Free Press Journal](https://www.freepressjournal.in/amp/mumbai/mumbai-senior-citizen-loses-rs-395-lakh-to-kyc-fraud-after-downloading-anydesk-app)
- HDFC Bank told customers to uninstall such apps. — [India TV](https://www.indiatvnews.com/technology/news-online-banking-scam-rbi-hdfc-and-other-banks-warn-about-this-app-used-for-stealing-money-534670)

**UPI collect requests:**
- **NPCI's circular of 29 Jul 2025 ended UPI P2P "collect requests" from 1 Oct 2025** to curb fraud. **Merchant collect requests remain**, and send-money and **QR-code payments are unaffected**. — [Business Today](https://www.businesstoday.in/personal-finance/banking/story/npci-to-tighten-upi-rules-peer-to-peer-collect-feature-to-end-in-october-489244-2025-08-13); [YourStory](https://yourstory.com/2025/08/npci-to-ends-p2p-collect-requests-on-upi-by-october-amid-fraud-concerns)

**Reporting and scam awareness:**
- Only **8% of adults 60+ know how to complain about cybercrime or report fraud on the national portal**, against 24.2% of younger adults. The figure is **6% for older women and 4% for older rural residents** (CMS:T 2025). — [Ideas for India](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens)
- **Navi Mumbai:** only 15% of seniors are very confident identifying scams; 65% are somewhat confident, 12.5% not confident. — [IRE Journals](https://www.irejournals.com/paperhtml/1725520/1725520.html)

### Inferences
- **Average loss per complaint (computed):** about ₹3.87 lakh per senior complaint (₹4,005.12 crore ÷ 1,03,488), against about ₹81,000 per complaint by women. Seniors lose fewer but much larger sums, typically their savings.
- **Update the safety-net demo.** The plan's example trap ("you never need to enter your PIN to *receive* money") was classically delivered through P2P collect requests, and NPCI ended those on 1 Oct 2025. The same trick still works through QR codes and merchant-style requests. The more current, higher-loss patterns for elders are digital-arrest video calls, fake KYC calls that ask the victim to install a screen-sharing app, and pension/life-certificate "update" calls asking for OTPs. A demo built on one of these will look current to judges.
- **The Telangana cases share a pattern:** prolonged isolation over days, impersonation of authority, and rescue when a third party (bank, assistant) was told. Sahay's "tell family now" alert targets exactly this break-the-isolation moment.
- **Do not promise family remote support via AnyDesk/TeamViewer-style tools.** These are the same tools scammers use. Sahay should teach "never install apps a caller asks for".

### Gaps
- No AP- or Telangana-specific totals for elderly cyber-fraud victims were found; only individual cases. The NCRP state-wise elderly breakdown is not public in what I found.
- RBI Annual Report 2024-25 figures on digital-payment fraud and UPI-specific fraud data were not retrieved.
- No post-1 Oct 2025 data on whether ending collect requests reduced elderly fraud.
- Shares of "investment/trading" scams vs "KYC" scams vs "digital arrest" among elderly victims specifically: not available, since NCRB does not maintain it.

## 4. Existing solutions and where they fall short (which remember the user or teach progressively?)

### Takeaway
Existing tools fall into four groups, and none combines "teaching + per-person memory + no reading + Telugu + family loop" in one product:
1. **Do-it-for-you AI assistants** (Gemini Live: Telugu voice, screen sharing)
2. **Alternative payment rails** (UPI 123PAY / Hello UPI: tiny adoption)
3. **One-off training programmes** (PMGDISHA excluded people over 60 by design; NGO classes reach thousands, not millions)
4. **Senior-care apps** (Khyaal, Emoha: community/care, not on-screen teaching)

The closest academic prior art is WePilot (2025), a chatbot with family helpers, tested in China.

### Cited Findings
**AI assistants:**
- **Gemini Live:** Hindi launched Oct 2024, and Google announced Telugu among 8 further Indian languages. — [Google India blog](https://blog.google/intl/en-in/company-news/outreach-initiatives/google-for-india-2024-bringing-ai-to-every-indian-across-our-products/)
  - Beebom reports the languages went live. — [Beebom](https://beebom.com/gemini-live-supports-indian-languages)
  - **Search Live** (voice search in AI Mode) added Telugu in 2026. — [Google India blog](https://blog.google/intl/en-in/products/explore-communicate/search-live-comes-to-more-indian-languages/)
- **Gemini Live screen/camera sharing** became free on Android 10+ devices with 2 GB+ RAM (Apr 2025). — [Android Central](https://www.androidcentral.com/apps-software/gemini-lives-new-video-streaming-and-screen-sharing-to-work-on-any-android-device)
  - Screen sharing **stops when the session is paused or the screen locks**, and the user must restart it. — [GSMArena](https://www.gsmarena.com/gemini_live_with_camera_and_screen_sharing_is_now_available_to_all_android_users-news-67447.php)

**Payment rails for feature phones and voice:**
- **UPI 123PAY** (RBI/NPCI, launched Mar 2022) lets feature-phone users pay without internet via IVR, missed call, app or sound-based payments. — [MicroSave](https://www.microsave.net/2023/10/10/upi-123pay-the-four-leaf-clover-for-feature-phone-based-payments-in-india/); [NPCI](https://npci.org.in/what-we-do/upi-123pay/product-overview)
- **Hello! UPI** is RBI's conversational voice payment mode. It started in Hindi and English, with more languages to follow; Telugu support is unconfirmed. — [WeNotice guide](https://wenotice.in/guides/hello-upi-voice-payments-billpay-connect)
- **Adoption is tiny:** UPI 123PAY was **under 0.1% of UPI transactions in FY2024-25**. — [Upstox](https://upstox.com/news/personal-finance/latest-updates/upi-on-a-feature-phone-what-works-what-doesn-t-and-how-safe-is-it/article-199752/)
- The older *99# USSD channel's volume fell from 2.44M (2017) to 1.47M (2022). — [MicroSave](https://www.microsave.net/2023/10/10/upi-123pay-the-four-leaf-clover-for-feature-phone-based-payments-in-india/)
- PhonePe launched its own UPI 123Pay in 2026 after acquiring GSPay in June 2025. — [Business Today, Sep 2026](https://www.businesstoday.in/technology/news/story/phonepe-brings-internet-free-upi-payments-to-feature-phones-expanding-digital-access-across-india-552459-2026-09-01)

**Government training:**
- **PMGDISHA**, the flagship rural digital literacy scheme, **was limited to ages 14–60**, one person per eligible household. — [MyScheme](https://www.myscheme.gov.in/schemes/pmgdisha)
  - It **ended 31 Mar 2024** with 7.35 crore enrolled, 6.39 crore trained and 4.78 crore certified. — [Lok Sabha reply AU271](https://eparlib.nic.in/bitstream/123456789/2980754/1/AU271_OFPMyV.pdf); [PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=2037600)

**NGOs:**
- **Agewell Foundation** reports giving **digital literacy to over 25,000 older people over four years**. In its 2017 survey only 4.5% of elders knew of any training facility. — [Agewell UN submission](https://social.un.org/ageing-working-group/documents/tenth/Inputs%20NGOs/AgewellFoundation_Subs_Education_training.pdf); [Business Standard 2017](https://www.business-standard.com/article/pti-stories/digital-illiteracy-marginalising-elderly-survey-117092700568_1.html)

**Senior-focused startups:**
- **Khyaal** offers digital literacy training, community, games, a payment card and an AI "Memory Lane" feature. It was founded after its founder helped his father with technology.
  - Claimed reach is 20 lakh to 30 lakh seniors (company figures, unverified). — [The Better India](https://thebetterindia.com/383324/khyaal-app-senior-citizens-living-ageing-community-virtual)
  - It has raised about $5.4M in total. — [Inc42](https://inc42.com/?p=441318)
- **Emoha** is an emergency and care-services app, not smartphone training. — [Google Play](https://play.google.com/store/apps/details?id=com.emoha)

**Family remote-support tools:**
- AnyDesk/TeamViewer-type apps are the vector in KYC frauds, and banks tell customers to uninstall them. — [India TV](https://www.indiatvnews.com/technology/news-online-banking-scam-rbi-hdfc-and-other-banks-warn-about-this-app-used-for-stealing-money-534670); [Free Press Journal](https://www.freepressjournal.in/amp/mumbai/mumbai-senior-citizen-loses-rs-395-lakh-to-kyc-fraud-after-downloading-anydesk-app)
- AnyDesk itself says genuine officials will not remotely access your device. — [AnyDesk abuse page](https://support.anydesk.com/Abuse)

**Academic prior art:**
- **WePilot (ACM, Oct 2025; Zhang et al.):** a chatbot that brings in younger family members to help older adults solve smartphone problems together. It was evaluated with 12 older-adult/family pairs and improved efficiency and experience. **The page does not mention per-user memory or adaptation over time.** — [VTechWorks](https://vtechworks.lib.vt.edu/items/6c893147-ddd3-493b-8351-fa27dc774da4)
- **Text-free UIs for low-literate users (Microsoft Research India):**
  - **Text-based interfaces were unusable by first-time low-literacy users** and error-prone for literate novices.
  - Among 58 non-literate and semi-literate users in Bangalore, a **graphical UI had the highest task completion**; a spoken-dialogue UI was faster for those who understood it.
  - Source: [Medhi et al., ACM ToCHI 2011](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/ToCHI2711_Medhi.pdf)
  - Non-textual designs with photos and voice were **strongly preferred**. — [MSR project page](https://www.microsoft.com/en-us/research/project/uis-low-literate-users/)

**Assisted access as policy:**
- Experts recommend **permanent assisted access** (banks, CSCs, post offices, pension offices) without sharing PINs, plus **senior-friendly, assisted cybercrime complaint filing**. — [Ideas for India](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens)

### Inferences
- **Positioning:** Gemini-style assistants now speak Telugu and can see the screen. Sahay's defensible differences are therefore not "voice in Telugu" alone but:
  1. Teaching, so the grandparent becomes independent, rather than doing the task for them.
  2. Persistent per-person learning memory with fading help.
  3. Non-literate design (picture cards, no text), validated by Medhi et al.
  4. A family loop with scam alerts.
- I found no source showing Gemini Live keeps a per-user learning profile; treat "it forgets you" as a claim to demo, not a cited fact.
- **PMGDISHA's 14–60 cap is a sharp pitch point:** India's main digital-literacy scheme excluded people over 60 by design, and it ended in 2024.
- **UPI 123PAY's under-0.1% share** suggests that new payment rails alone do not solve the problem. Elders need guidance on the apps their families already use (PhonePe, Google Pay, WhatsApp).
- **WePilot is the closest prior art.** Sahay should cite it as related work and differentiate on non-literacy, long-term memory, fading help, Indian languages and scam protection.

### Gaps
- Not researched due to tool budget:
  - Android accessibility and "Easy mode" / simplified launchers (Samsung Easy Mode, BIG Launcher)
  - Nightingales Medical Trust's programmes
  - Samarth
  - NPCI/RBI campaigns ("RBI Kehta Hai", UPI Safety awareness)
- Whether Gemini Live keeps cross-session personal memory in Telugu voice mode was not verified.
- Hello! UPI Telugu availability: sources conflict or are unclear.

## 5. What do qualitative studies say about how older Indians learn phones?

### Takeaway
Elders learn mainly from children and grandchildren (more than half cite them as their "digital guides"). Those guides are often impatient and explain too fast (71% and 49% of elders say so). Elders find technology confusing (66%) and fear making errors (51%). They strongly prefer one-to-one, step-by-step guidance (87.5% in one study), and one-off training fades without follow-up. In the family-learning research (from China), learning is a recurring, stage-based process in which family members shift between supporter, protector and monitor roles.

### Cited Findings
**How elders learn, and what goes wrong:**
- **HelpAge 2025 (urban, includes Hyderabad):**
  - **54% of children and 52% of grandchildren act as digital guides** for elders.
  - Elders cite **youth's lack of patience (71%) and fast explanations (49%)**.
  - Youth see elders as disinterested (78%) or forgetful (66%).
  - **66% of elders find technology confusing; 51% fear making errors.**
  - Source: [HelpAge India](https://www.helpageindia.org/news/helpage-india-report-calls-for-strengthening-intergenerational-bonds)
- **Navi Mumbai:** **87.5% prefer individual guidance**; 12.5% prefer a step-by-step practical session. Biggest difficulties: confusing steps (45%) and fear of mistakes (22.5%). The authors recommend printed step-by-step cards. — [IRE Journals, 2026](https://www.irejournals.com/paperhtml/1725520/1725520.html)
- **Single-session training works short-term** (70% independent) but needs **follow-up for retention and carry-over**. — [Das & Sethi 2020, PMC7740952](https://pmc.ncbi.nlm.nih.gov/articles/PMC7740952/)
- **Agewell (2017):** 74.9% of digitally illiterate elders said the gap was hurting their lives, and **95% of elderly women** were digitally illiterate. — [Business Standard 2017](https://www.business-standard.com/article/pti-stories/digital-illiteracy-marginalising-elderly-survey-117092700568_1.html)

**Family-learning research (China):**
- Tang et al., CSCW 2022: interviews with 20 older adults and 18 younger family members.
- Younger family members act as **influencers, supporters, protectors and monitors**. Learning moves through **adoption, onboarding and maintenance** and "needs long-term and stage-based care".
- Protective impulses cause tension: younger relatives check on or control elders' use.
- Recommendation: treat learning as a **collaborative family activity**.
- Source: [Tang et al. PDF](https://xinrutang.github.io/file/FamilyCSCW22/FamilyCSCW22.pdf)
- **Note:** the setting is China, not India. One search summary wrongly called it Indian.

**Broader framing:**
- Systematic review (Chattopadhyay & Mubashshira, arXiv Aug 2026, 36 studies): support for older adults' digital activities is **"relational, ongoing, and aimed at preserving their functional independence"**. **"Technology caregiving involves burden, like traditional care"**, and that burden is driven by constant change in digital systems. — [arXiv 2608.23751](https://arxiv.org/abs/2608.23751)

**Fraud victims:**
- Victims of digital arrest are kept isolated for days, and help arrives when a third party is told, as in the Kothagudem and Neredmet cases. — [ThePrint](https://theprint.in/india/telangana-cyber-security-bureau-rescues-80-yr-old-doctor-family-from-digital-arrest/2791215/); [Telangana Today](https://telanganatoday.com/tgcsb-saves-rs-85-20-lakh-from-digital-arrest-fraud-targeting-hyderabad-man)
- A small Mumbai study of 6 victims (cited second-hand) reports **shame and rare recovery** of losses. — [IRE Journals](https://www.irejournals.com/paperhtml/1725520/1725520.html)

**Rural household practice:**
- Rural older couples often share one smartphone. — [SAGE 2025](https://journals.sagepub.com/doi/10.1177/20501579251378548)

### Inferences
- **Sahay's core value can be stated as "a patient grandchild who never gets tired and remembers what Amma already knows."** This addresses the two top complaints, impatience and fast explanations, as well as the 51% fear of errors.
- **Shame is a barrier to reporting fraud.** Scam alerts to family should be framed kindly ("Amma did the right thing by stopping"), not as surveillance. This also respects the "protector/monitor" tension Tang et al. describe.
- **Shared phones mean Sahay's memory must handle more than one learner per device.** The Hindsight memory bank should be per person, not per phone.

### Gaps
- No peer-reviewed India-specific HCI paper (CHI/ICTD/COMPASS) on older adults learning smartphones was confirmed in the time available. A snippet claimed an urban-India interview study found grandchildren matter more than formal instruction, but I could not verify which paper; candidates are the Hyderabad ethnography "Playing second innings online" ([ResearchGate](https://www.researchgate.net/publication/286932987_Playing_second_innings_online_an_ethnographic_study_on_the_Internet_Usage_among_the_urban_Indian_middle_class_senior_citizens_of_Hyderabad_India)) and Bansal & Choudhary 2023 ([Emerald](https://emerald.com/insight/content/doi/10.1108/WWOP-08-2023-0032)).
- No Telugu-speaking-elder qualitative study was found. The team's own grandparent interviews would be original evidence.
- "Fear of breaking the phone" specifically, as opposed to fear of errors in general, was not found as a measured item.

## 6. From the gaps: 5–10 specific, feasible feature ideas for Sahay (4-day build, simulated phone)

### Takeaway
The highest-value additions follow where the evidence points: high-loss scam patterns (digital arrest, screen-sharing KYC, pension/life-certificate calls), the near-total lack of reporting know-how (8%), fear of errors (51%), impatient family teachers (71%), shared phones, and once-a-year pension tasks. Each idea below uses Hindsight memory in a visible way and can be faked reliably in a browser phone.

### Cited Findings
The evidence each idea rests on:
- Seniors' 2025 losses of ₹4,005 crore across 1,03,488 complaints — [The CSR Journal](https://thecsrjournal.in/over-1-lakh-senior-citizens-4-63-lakh-women-reported-financial-cyber-fraud-complaints-2025/)
- Digital arrest: 1.23 lakh cases in 2024 — [PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=2114750)
- 8% of 60+ know how to report cybercrime — [Ideas for India](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens)
- AnyDesk KYC frauds — [Free Press Journal](https://www.freepressjournal.in/amp/mumbai/mumbai-senior-citizen-loses-rs-395-lakh-to-kyc-fraud-after-downloading-anydesk-app)
- Life-certificate OTP scams — [CPAO](https://cpao.nic.in/); [Business Today](https://www.businesstoday.in/personal-finance/retirement-planning/story/digital-life-certificates-sbi-issues-warning-before-annual-life-certificate-submission-deadline-452659-2024-11-05)
- DLC 4.0: 91 lakh+ face-authentication certificates — [PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=2196906)
- AP doorstep cash pensions — [Deccan Chronicle](https://www.deccanchronicle.com/southern-states/andhra-pradesh/934-lakh-pensioners-under-nsap-in-ap-1989720)
- 51% fear errors, 71% cite youth impatience, 52% have grandchildren as guides — [HelpAge 2025](https://www.helpageindia.org/news/helpage-india-report-calls-for-strengthening-intergenerational-bonds)
- 87.5% prefer individual guidance; printed cards recommended — [IRE Journals](https://www.irejournals.com/paperhtml/1725520/1725520.html)
- Rural couples share one phone — [SAGE 2025](https://journals.sagepub.com/doi/10.1177/20501579251378548)
- Over half of 60+ partly on feature phones — [Ideas for India](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens)
- One-session training fades without follow-up — [PMC7740952](https://pmc.ncbi.nlm.nih.gov/articles/PMC7740952/)
- NPCI ended P2P collect requests on 1 Oct 2025; QR payments unaffected — [Business Today](https://www.businesstoday.in/personal-finance/banking/story/npci-to-tighten-upi-rules-peer-to-peer-collect-feature-to-end-in-october-489244-2025-08-13)

### Inferences
Ideas ranked by **impact × feasibility × Hindsight showcase**. Items marked NEW are not in PLAN.md; EXTENDS builds on an existing plan item.

1. **"Digital-arrest breaker": a scam-call co-pilot (NEW; highest impact).**
   - **Scenario:** the simulated phone receives a WhatsApp video call from "CBI Officer" with a uniform photo, saying "you are under digital arrest, transfer money for verification, don't tell anyone."
   - **What Sahay does:**
     - Speaks in Telugu: "STOP. Real police never ask for money on a video call. You are not in trouble."
     - Shows a big picture card: police cap with a red ✗ over a rupee sign.
     - Offers one-tap "Call Chinna" (her real family member, from memory) and one-tap "1930".
     - Sends a Telegram alert to family: "Amma got a fake police call. She is safe; please call her."
   - **Memory angle:** remembers past scam attempts ("second fake-police call this month") and which safety rules she has already learned. The warning shortens as she masters it, but never disappears for money.
   - **Why:** this is the largest per-victim loss pattern, and the Telangana cases show rescue happens when someone else is told.
2. **"Who asked you to install this?" screen-sharing / KYC trap guard (NEW).**
   - **Scenario:** a simulated SMS or call says "Your bank KYC is expiring; install QuickSupport/AnyDesk and read the 9-digit code."
   - **What Sahay does:** intercepts the "install app" flow with a spoken STOP. Memory holds a family rule: "My family never asks me to install apps over the phone."
   - **Why:** documented elderly losses, plus RBI/NPCI warnings. It also tells judges why Sahay itself never uses remote control.
3. **Pension and life-certificate companion, localised for AP and Telangana (NEW; strong Telugu-state angle).**
   - **Pension type in memory:** e.g. "Amma = NTR Bharosa, cash at door on the 1st" vs "Nanna = bank-credited service pension."
   - **"Did my pension come?":** answered correctly for each type. For doorstep cash: "The secretariat staff come on the 1st. If they didn't come, call X." For bank pensions: guided balance check.
   - **November life certificate:** a guided face-authentication rehearsal using memory of last year ("last time the face scan failed in dim light; sit by the window").
   - **Seasonal scam warning:** "No pension officer will call for your OTP."
   - **Why:** a once-a-year task is guaranteed to be forgotten, which makes it the perfect demo of long-term memory.
4. **Practice mode with pretend money (NEW; directly addresses the 51% fear of errors).**
   - Before a real UPI payment, she rehearses on a "toy" payment screen with a pretend ₹1. Nothing real happens, and Sahay says so in Telugu.
   - Memory tracks practice success, and Sahay suggests the real thing once she succeeds twice without help.
   - **Demo line:** "She practised 3 times, then paid the electricity bill alone."
5. **Family voice prompts: the grandchild teaches once, Sahay repeats patiently forever (EXTENDS "family can teach Sahay").**
   - The grandchild records short voice clips once, through the browser mic, e.g. "Ammamma, now press the green button."
   - Sahay plays the grandchild's own voice at the right step, slowly, as often as needed.
   - **Why:** grandchildren are the main teachers (52%), but elders complain about impatience (71%) and fast explanations (49%). This keeps the family warmth and removes the impatience. It is also easy to build: audio record and playback plus a step ID.
6. **Who-is-using picker for shared phones (NEW; small build, big memory showcase).**
   - The start screen shows two big face photos (Amma / Nanna). Each has their own Hindsight memory bank, skill levels and known stumbles.
   - **Demo:** the same task gets full guidance for Nanna and a single hint for Amma.
   - **Why:** rural couples often share one phone, so per-person memory is a real requirement, not a gimmick.
7. **One-tap "Help me report" in Telugu after a scam (NEW).**
   - Sahay asks 3–4 spoken questions (what happened, when, how much, which number).
   - It builds a simple summary card (transcript plus amount/time) and sends it to family on Telegram, with a big "Call 1930" button and the advice to call immediately.
   - **Why:** only 8% of people 60+ (4% rural, 6% older women) know how to report, while I4C fund-freezing depends on fast reporting. Rule: never ask for or store OTP, PIN or account numbers.
8. **Printable "fridge card" picture guide (EXTENDS Picture Guides; reaches feature-phone households).**
   - The personalised picture strip (grandson's photo, her known-mistake ✗) is exported as a one-page printable PDF, or sent to family to print, to stick beside the phone.
   - **Why:** printed step cards were recommended for seniors, they work when she is offline or alone, and they serve households still partly on feature phones. Memory makes each card personal and shorter over time.
9. **Spaced "safety rule" refreshers (NEW; small).**
   - Once a week, Sahay asks one spoken yes/no question in Telugu, e.g. "If a police officer on video call asks for money, is it real?"
   - Memory tracks which rules she knows and fades the ones she has mastered, the same fading model as for skills.
   - **Why:** one-off training decays without follow-up, and only 15% of seniors in one study were very confident spotting scams.
10. **Update the existing payment scam demo (fix, not a feature).**
    - Replace or augment the "PIN to receive money / collect request" scenario: P2P collect requests ended on 1 Oct 2025.
    - Use a **"scan this QR to receive your refund/prize"** message instead (QR payments are still allowed), or the digital-arrest call. A judge who knows UPI may flag the outdated scenario otherwise.

**Pitch-ready numbers** (each with its source above):
- ₹4,005 crore lost by 1.03 lakh seniors in 2025 (about ₹3.9 lakh each)
- only about 42–45% of 60+ have smartphones, and only 5% of urban elders use online banking/health apps
- 66% find technology confusing and 51% fear errors
- 71% say young family members are impatient when teaching
- PMGDISHA covered only ages 14–60
- only 8% of 60+ know how to report cyber fraud
- Telangana literacy is about 33.5% for ages 50–79 (Census 2011)

### Gaps
- Feasibility of the ideas is my judgement; none has been tested with Telugu-speaking elders. The team's grandparent interviews should check ideas 3–6 in particular: whether elders want practice mode, whether a grandchild's recorded voice is welcome, and whether the shared-phone pattern holds in their families.
- No source confirms how AP doorstep pension staff verify identity (biometric/face), which would affect exactly how "pension day" guidance should work.
- Whether a QR-code "receive money" scam is currently common against elders specifically was not verified with data; it is suggested because QR payments remain allowed after the collect-request change.
