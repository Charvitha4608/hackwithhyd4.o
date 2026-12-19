# LinkedIn post - Person A (memory design angle)

Pairs with `article-A-memory-design.md`. Replace `<<REPO URL>>` before posting.
Post the article URL as the FIRST comment. Body is 799 characters.

---
Agent memory is not a bigger context window.

I built an assistant that walks first-time smartphone users over 60 through tasks, one button at a time. It should talk less every day.

Split one event stream two ways: Hindsight agent memory holds the narrative, dated and corroborated. A deterministic scoreboard holds the counts the engine decides on.

No memory calls inside the interaction loop. One recall per bank at task start, in parallel.

Every write is scrubbed before the client sees it, never by a vendor filter.

Before: full guidance on every step, forever.
After: 37% of steps need a spoken direction, 89% right first time, unaided.

The surprise: the citation beat the recall. Every hint shows the memory behind it.

Code: <<REPO URL>>

#AIAgents #AgentMemory #Hindsight #AIMemory #LLM
---

## First comment (post immediately after)
Full write-up: <<ARTICLE URL>>

## Second comment
Here's Hindsight if you want to check it out: https://github.com/vectorize-io/hindsight
