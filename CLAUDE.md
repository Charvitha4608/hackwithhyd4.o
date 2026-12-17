# CLAUDE.md

All project rules live in AGENTS.md (shared with every other coding agent). Read it first; it is imported here:

@AGENTS.md

## Claude Code specifics
- For any task that touches more than one file, make a plan first and wait for the human's approval before editing.
- Say at the start of your reply which Band session you are (**Core** or **Phone UI**) and stay inside that session's folders (AGENTS.md section 8). Prompts in BUILD_GUIDE.md labelled Lead, Brain or Memory belong to Core.
- Before writing code against Hindsight, Sarvam, Groq or Telegram, fetch the current official docs page; do not rely on memory (AGENTS.md section 6).
- End every task with: what changed, which tests you ran and their result, and exactly what the human should click to see it working.
- The step-by-step build order and the copy-paste prompts are in BUILD_GUIDE.md. Do only the step you were given.
