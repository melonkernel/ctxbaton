---
name: ctxbaton
description: >
  Loads persistent project context at session start. Tracks todos, decisions,
  handoffs, and git state automatically. Use this to resume work across agents
  and sessions without losing context.
argument-hint: "[query]"
allowed-tools: Bash(ctxbaton *)
---

## Project context
!`ctxbaton context`

## Instructions

You now have full project context loaded above. Use it to resume work immediately.

When starting work on a task, mark it in progress:
`ctxbaton todo start <id>`

When finishing a task:
`ctxbaton todo done <id>`

When making an architecture or design decision:
`ctxbaton memory save --type decision "<what was decided and why>"`

When ending a session or handing off to another agent:
`ctxbaton memory save --type handoff "<what you were doing, what's next, any blockers>"`

To resume after a break or unexpected session end:
`ctxbaton replay --since 2h`

To search past decisions and context:
`ctxbaton search "<query>"`

To add a new todo:
`ctxbaton memory save --type todo "<task>"`
