# ClawShield 🛡️

**Universal Emergency Triage Agent**
OpenClaw Hackathon 2026 · Ibrahim · March 2026

> "OpenClaw helps people be understood fast when stress, disability, or danger makes communication hard."

## Core Loop

```
Photo drops → Triage appears → Voice call happens → Transcript streams back
```

## Stack

| Layer          | Tech                                      |
|----------------|-------------------------------------------|
| Agent          | OpenClaw (Node.js)                        |
| Interface      | Discord (bot + slash commands + threads)   |
| Vision & LLM   | Claude API (vision + text)                |
| Dispatcher Sim | Claude (911 operator system prompt)       |
| Voice          | ElevenLabs TTS                            |
| Telephony      | Twilio SIP                                |

## Quick Start

```bash
cp config/.env.example config/.env
# Fill in: DISCORD_TOKEN, CLAUDE_API_KEY, ELEVENLABS_API_KEY, TWILIO_*
npm install
npm run dev
```

## Project Structure

```
clawshield/
├── src/
│   ├── bot/            # Discord bot — events, commands, thread mgmt
│   ├── vision/         # Image → Claude vision → structured JSON
│   ├── triage/         # Vision JSON + text + location → 911 script
│   ├── voice/          # ElevenLabs TTS + Twilio call orchestration
│   └── dispatcher/     # Simulated 911 dispatcher (Claude instance)
├── prompts/            # System prompts (vision, dispatcher, voice agent)
├── config/             # Env templates, Discord server setup
├── docs/               # Full project plan, demo script, risk register
└── scripts/            # Setup helpers, demo runner
```

## Build Priority

| #  | Task                                  | Time   | Priority |
|----|---------------------------------------|--------|----------|
| 1  | Discord bot skeleton                  | 1–2h   | P0       |
| 2  | Vision analysis pipeline              | 2–3h   | P0       |
| 3  | Triage report assembly                | 1–2h   | P0       |
| 4  | Voice call simulation                 | 2–3h   | P0       |
| 5  | User override mid-call                | 1h     | P1       |
| 6  | Slash commands (/sos, /report)        | 1–2h   | P2       |
| 7  | Safety profile (pre-saved info)       | 1h     | P2       |
| 8  | Multi-language auto-detection         | —      | P2       |

**MVP = Tasks 1–4 (6–10 hours)**

## Demo (3 min)

1. **Problem** (30s): "911 was built for voice. We built ClawShield for every other interaction model."
2. **Live demo** (90s): Deaf user scenario — photo drop → triage → voice call → live transcript → mid-call correction
3. **Impact** (60s): Walk 7 universal personas, close with vision

## Hard Cuts (V1)

- ❌ Real 911 calling — simulated only
- ❌ Public channel intake — DM/private threads only
- ❌ "All disabilities" scope — lead with deaf persona
- ❌ Complex Discord Activity UI
