# 🛡️ ClawShield

**Universal Emergency Triage Agent**
OpenClaw Hackathon 2026 · Ibrahim · March 2026

> "OpenClaw helps people be understood fast when stress, disability, or danger makes communication hard."

## Core Loop

```
Photo drops → Triage appears → Voice call happens → Transcript streams back
```

## Who This Helps

- **Anyone hiding** — home invasion, active threat. Can't speak. Can text.
- **Anyone in shock** — can't form sentences. Point camera and type "help."
- **Non-English speakers** — bot translates and communicates with dispatch.
- **Children** — photo + "my mom won't wake up."
- **Hands occupied** — doing CPR. Agent handles dispatch.
- **Anonymous bystanders** — don't want voice on a 911 recording.
- **Deaf and hard-of-hearing** — the emotional core of the demo.

## Architecture

```
User (Discord) → Discord Bot → Vision Analysis (Claude)
                              → Triage Report Builder
                              → Voice Pipeline (ElevenLabs TTS)
                              → Simulated Dispatcher (Claude)
                              → Live Transcript → back to Discord thread
```

## Quick Start

### 1. Prerequisites
- Python 3.11+
- Discord Bot Token ([Developer Portal](https://discord.com/developers/applications))
- Anthropic API Key
- ElevenLabs API Key

### 2. Install
```bash
git clone https://github.com/IbDaGib/Openclaw-Hackathon.git
cd Openclaw-Hackathon
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Fill in your keys in .env
```

### 3. Discord Bot Setup
1. Create app at https://discord.com/developers/applications
2. Bot → enable **MESSAGE CONTENT INTENT**
3. OAuth2 → URL Generator → select `bot` + `applications.commands`
4. Permissions: Send Messages, Create Public Threads, Attach Files, Read Message History, Manage Threads
5. Invite bot to your server
6. Create a `#report-emergency` channel

### 4. Run
```bash
python bot.py
```

### 5. Test
Drop a photo in `#report-emergency` with text like:
> "Car accident on Main Street, someone is on the ground not moving"

## Project Structure

```
├── bot.py              # Discord bot — message listener, thread manager
├── triage_agent.py     # Vision analysis + triage report assembly
├── voice_pipeline.py   # ElevenLabs TTS + simulated dispatcher loop
├── prompts.py          # All system prompts (vision, triage, dispatcher, voice)
├── config.py           # Env loading + validation
├── requirements.txt
├── .env.example
├── docs/
│   ├── PROJECT_PLAN.md # Full consolidated project plan
│   └── DEMO_SCRIPT.md  # 3-minute hackathon demo script
└── README.md
```

## Build Priority

| # | Task | Time | Priority |
|---|------|------|----------|
| 1 | Discord bot skeleton | 1–2h | P0 ✅ |
| 2 | Vision analysis pipeline | 2–3h | P0 ✅ |
| 3 | Triage report assembly | 1–2h | P0 ✅ |
| 4 | Voice call simulation | 2–3h | P0 ✅ |
| 5 | User override mid-call | 1h | P1 ✅ |
| 6 | Slash commands (/sos) | 1–2h | P2 |
| 7 | Safety profile | 1h | P2 |

## Demo (3 min)

See [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for the full script.

## Hard Cuts (V1)

- ❌ Real 911 calling — simulated only
- ❌ Public channel intake — DM/private threads only
- ❌ "All disabilities" scope — lead with deaf persona
