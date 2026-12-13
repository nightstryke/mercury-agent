---
title: "Multi-user"
description: "Several people on one install, each with their own memory, sessions, skills and personality"
---

# Multi-user

By default an install has one owner. Multi-user lets several people share it: each gets their own
**profile** (memory, sessions, skills, personality, cron jobs), while model settings and provider API
keys stay shared so you manage them once.

It is off until you run `mercury users init`. An install that never does behaves exactly as before.

## How it works

- Every user owns one profile. The install's existing agent (the `default` profile) becomes the first
  admin's, so nothing is moved or lost.
- Each messaging account a user owns (`telegram:123456789`) is approved on the shared bot and routed to
  their profile. Their memory, history and files are never visible to another user's agent.
- **Hybrid sharing.** A new profile starts from a copy of the base profile's config, provider keys and
  skills. It does **not** copy the base profile's `MEMORY.md`/`USER.md` or messaging-channel tokens.
  `mercury users sync` re-applies the shared part (`model`, `providers`, `auxiliary`, fallback settings
  and non-channel `.env` keys) after you change it; a user's other settings are left alone.
- **Roles.** Admins may run every slash command. Other users get `/help`, `/whoami` and the commands in
  `mercury users settings --user-commands` (default: `/new /reset /status /stop /retry /undo /title
  /resume /usage /history`). Gating applies on platforms where at least one registered account exists.

## Set it up

```bash
mercury users init mike --identity telegram:111111111     # you, the first admin
mercury users add alice --identity telegram:222222222     # a new person
mercury users list
```

The gateway needs `gateway.multiplex_profiles` (the default), and a running gateway picks up changes
without a restart.

### Let new people pair

With multi-user on, approving a pairing request creates a user and profile for the sender:

```bash
mercury pairing list
mercury pairing approve telegram <request-id>      # alice now has her own agent
```

Turn this off with `mercury users settings --auto-provision off` (the sender is then approved on the
shared bot but keeps no private profile until you run `users add`).

### Other commands

```bash
mercury users link alice discord:987654321    # a second account for the same person
mercury users suspend alice                   # revoke access; nothing is deleted
mercury users resume alice
mercury users remove alice                    # keeps her profile; add --delete-profile to erase it
mercury users sync                            # push base model/provider changes to every user
mercury --user alice chat                     # run the CLI as alice's agent
```

## What this does and does not isolate

| Surface | Per-user? |
|---|---|
| Messaging gateway (DMs) | Yes: routed by sender to their profile. |
| CLI / TUI | Selection only: `--user alice` picks her profile. Anyone who can run `mercury` as your OS account can pick any user. Use separate OS accounts for a real boundary. |
| Web dashboard / Desktop | One instance per user (`mercury --user alice dashboard`, own port). A shared dashboard login is **not** multi-user: it embeds a terminal and every sign-in still acts as the owner. |
| Group chats | Routes match the sender in any chat, so in a shared group each registered member may be answered by their own agent. Group behaviour is untested. |

**External memory providers** (Honcho, mem0, Hindsight, ...): a new profile copies the provider's
settings verbatim, so two users may share one remote memory bank unless the provider keeps a separate
namespace per profile. `mercury users add` warns when this applies.

**Tools run as the OS user** that runs the gateway. Profile isolation separates agent state, not
file-system or shell access; give users the `terminal`/file tools only if you trust them, or run the
gateway's terminal backend in a container.
