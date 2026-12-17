# Community bank seed (de-identified patterns only)
> Loaded into the `sahay-community` Hindsight bank by `scripts/setup_banks.py`. Every line passes `privacy.scrub()` first; Hindsight Memory Defense is requested too but is Enterprise-only on Cloud, so scrub() is the real control.
> **Tags:** each line starts with `[kc:<kc>]` (retained with tag `kc:<kc>`, so the engine can match it to a step's known slip) or `[safety:<rules>]`. The tag prefix is not part of the retained text.
> **Rules:** no names, no phone numbers, no amounts, no places, no dates tied to a person. Each line is a pattern across many elders.
> These seed lines are **simulated** (written by the team from the planning research and interviews); label them "simulated cohort" in the UI until real pilot data replaces them.

- [kc:find_star] In the Phone app, elders often tap the clock (Recents) that sits right next to the star (Favourites), and then feel lost.
- [kc:find_star] Tapping an entry in Recents starts a voice call at once, which frightens elders who meant to open a contact.
- [kc:find_video_button] On a contact's page, elders often press the voice-call handset when they wanted the video camera next to it.
- [kc:bank_find_send] Elders often look for the Send button in the payment app among several similar blue buttons.
- [safety:R3,R4] Fake police or "CBI officer" messages usually say "do not tell anyone" and ask for money to "clear your name".
- [safety:R6] Fake KYC calls ask elders to install a screen-sharing app such as AnyDesk.
- [safety:R5] Fake pension or life-certificate calls ask for an OTP.
