# ClawShield — Full Project Plan

## 1. Executive Summary

ClawShield is a Discord-native emergency triage agent built on OpenClaw that removes every barrier between witnessing an emergency and getting help dispatched. It combines AI vision analysis, structured intake, and voice synthesis to serve anyone who cannot or should not call 911 directly.

**Key reframe:** This is NOT an accessibility tool for disabled people. It is a universal emergency communication layer. The deaf user is the most emotionally resonant demo, but the product serves everyone.

## 2. The Problem

Traditional 911 systems are voice-first. Text-to-911 coverage is patchy and the UX is poor. This creates barriers for anyone where speaking is impossible, dangerous, or ineffective.

### 7 Universal Personas

1. **Hiding from an intruder** — Cannot speak. Can text and snap a photo through a crack.
2. **In shock after accident** — Shaking, can't form sentences. Can point camera and type "someone help."
3. **Non-English speaker** — Tourist/immigrant. Bot handles translation.
4. **A child** — Knows something is wrong. Can take a photo and type "my mom fell down."
5. **Hands occupied** — Performing CPR. Already dropped photo/text. Agent handles dispatch.
6. **Anonymous bystander** — Witnesses crime, doesn't want voice on 911 recording.
7. **Deaf or hard-of-hearing** — Can see perfectly, cannot speak on the call. The emotional core.

## 3. Strategic Decisions (Locked)

1. **Do NOT call real 911** — Simulated dispatcher only. Legal minefield avoided.
2. **Discord for intake, not emergency handling** — DM/private threads. Never public channels.
3. **Lead with deaf persona for demo** — Live transcript is the emotional hook.
4. **Universal framing** — TAM goes from ~11M deaf Americans to everyone with a phone.

## 4. System Architecture

### Flow

1. User drops photo + text in DM or uses `/sos`
2. Bot creates private thread
3. Claude vision analyzes image → structured JSON
4. Agent assembles triage report (vision + text + location)
5. User confirms (or 60s auto-confirm)
6. ElevenLabs TTS converts script → speech
7. Twilio call to simulated dispatcher (Claude instance)
8. Live transcript streams back to Discord thread
9. User can type corrections mid-call → agent incorporates

### Discord Server Structure

- `#report-emergency` — Drop reports or use `/sos`
- `#active-calls` — Live transcripts
- `#call-history` — Archived threads (future)
- `#how-to-use` — Onboarding

## 5. Risk Register

| Area | Risk | Status |
|------|------|--------|
| AI hallucination | Misidentifies severity | ⚠️ CAUTION |
| Latency | LLM + TTS + call = 5–10s delay | ⚠️ CAUTION |
| Discord privacy | Sensitive data transits Discord | ⚠️ CAUTION |
| Legal 911 | Automated voice to 911 | ❌ CUT |
| Upload limits | 10MB non-Nitro | ⚠️ CAUTION |
| No GPS | Must ask for address | ⚠️ CAUTION |

## 6. Future Roadmap

- Silent mode (intruder situations)
- Safety profiles (pre-saved medical/contacts)
- Multi-language auto-detect
- Non-emergency `/report` flow
- `/assist` flow (welfare checks)
- Smart home bridge (unlock doors for EMS)
- Mobile companion app
