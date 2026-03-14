"""
Voice Pipeline — Manages the simulated 911 call.

Flow:
1. Voice agent speaks the opening triage script (ElevenLabs TTS)
2. Simulated dispatcher (Claude) responds with a question
3. Voice agent answers using triage context (Claude → ElevenLabs TTS)
4. Repeat until dispatcher ends the call
5. Each exchange is streamed back to Discord as a live transcript

NOTE: For the hackathon demo, this is text-based with TTS for the agent side.
A full production system would use real-time voice streaming (WebSocket).
For the demo, generating audio files per exchange is sufficient.
"""

import json
import logging
import asyncio
from dataclasses import dataclass, field

import aiohttp
import config
import prompts

logger = logging.getLogger(__name__)

MAX_EXCHANGES = 8  # Cap the conversation length for demos


@dataclass
class CallExchange:
    """A single back-and-forth in the 911 call."""
    speaker: str  # "agent" or "dispatcher"
    text: str
    audio_url: str | None = None  # URL to ElevenLabs audio if generated


@dataclass
class CallSession:
    """Tracks the full state of a simulated 911 call."""
    call_script: str
    dispatcher_context: str
    location: str
    user_message: str
    exchanges: list[CallExchange] = field(default_factory=list)
    user_corrections: list[str] = field(default_factory=list)
    is_active: bool = True

    @property
    def conversation_history(self) -> list[dict]:
        """Build Claude message history from exchanges for the dispatcher."""
        messages = []
        for ex in self.exchanges:
            if ex.speaker == "agent":
                messages.append({"role": "user", "content": ex.text})
            else:
                messages.append({"role": "assistant", "content": ex.text})
        return messages

    @property
    def agent_context(self) -> str:
        """Build the full context string for the voice agent."""
        corrections = ""
        if self.user_corrections:
            corrections = "\n\nUSER CORRECTIONS (incorporate these):\n" + "\n".join(
                f"- {c}" for c in self.user_corrections
            )
        return prompts.VOICE_AGENT.format(
            dispatcher_context=self.dispatcher_context + corrections,
            location=self.location,
            user_message=self.user_message,
        )


async def _call_claude(system: str, messages: list[dict], max_tokens: int = 300) -> str:
    """Make a request to the Anthropic API."""
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": config.ANTHROPIC_API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    payload = {
        "model": config.CLAUDE_MODEL,
        "max_tokens": max_tokens,
        "system": system,
        "messages": messages,
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(url, headers=headers, json=payload) as resp:
            if resp.status != 200:
                body = await resp.text()
                raise RuntimeError(f"Claude API error {resp.status}: {body}")
            data = await resp.json()
            text_parts = [
                block["text"]
                for block in data.get("content", [])
                if block.get("type") == "text"
            ]
            return "\n".join(text_parts)


async def generate_tts_audio(text: str) -> bytes | None:
    """
    Convert text to speech using ElevenLabs API.

    Returns audio bytes (mp3) or None if TTS fails.
    For the hackathon demo, we save these as files and post them in Discord.
    """
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{config.ELEVENLABS_VOICE_ID}"
    headers = {
        "xi-api-key": config.ELEVENLABS_API_KEY,
        "content-type": "application/json",
    }
    payload = {
        "text": text,
        "model_id": "eleven_turbo_v2",
        "voice_settings": {
            "stability": 0.75,       # Calm and steady
            "similarity_boost": 0.75,
            "style": 0.1,            # Low expressiveness — professional tone
        },
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload) as resp:
                if resp.status == 200:
                    return await resp.read()
                else:
                    body = await resp.text()
                    logger.error(f"ElevenLabs error {resp.status}: {body}")
                    return None
    except Exception as e:
        logger.error(f"TTS generation failed: {e}")
        return None


async def get_dispatcher_response(session: CallSession) -> str:
    """
    Get the simulated dispatcher's next response.
    Uses the full conversation history so the dispatcher has context.
    """
    messages = session.conversation_history

    # If this is the first exchange, the agent's opening script is the user message
    if not messages:
        messages = [{"role": "user", "content": session.call_script}]

    response = await _call_claude(
        prompts.SIMULATED_DISPATCHER,
        messages,
        max_tokens=200,
    )
    return response.strip()


async def get_agent_response(session: CallSession, dispatcher_question: str) -> str:
    """
    Get the voice agent's response to a dispatcher question.
    The agent draws on the full triage context to answer.
    """
    # Build the prompt: system context + the dispatcher's question
    messages = [
        {
            "role": "user",
            "content": f"The 911 dispatcher just said: \"{dispatcher_question}\"\n\nRespond naturally.",
        }
    ]

    response = await _call_claude(
        session.agent_context,
        messages,
        max_tokens=200,
    )
    return response.strip()


async def run_call(
    session: CallSession,
    on_exchange: callable,
) -> list[CallExchange]:
    """
    Run the full simulated 911 call loop.

    Args:
        session: CallSession with triage context
        on_exchange: async callback(CallExchange) — called after each exchange
                     so the bot can post to Discord in real-time.

    Returns:
        List of all exchanges in the call
    """
    logger.info("Starting simulated 911 call...")

    # Step 1: Agent opens with the triage script
    opening = CallExchange(speaker="agent", text=session.call_script)
    session.exchanges.append(opening)

    # Generate TTS for opening (optional — skip if ElevenLabs quota is tight)
    audio = await generate_tts_audio(session.call_script)
    opening.audio_url = "opening.mp3" if audio else None

    await on_exchange(opening, audio)

    # Step 2: Conversation loop
    exchange_count = 0
    while session.is_active and exchange_count < MAX_EXCHANGES:
        exchange_count += 1

        # Dispatcher responds
        dispatcher_text = await get_dispatcher_response(session)
        dispatcher_exchange = CallExchange(speaker="dispatcher", text=dispatcher_text)
        session.exchanges.append(dispatcher_exchange)
        await on_exchange(dispatcher_exchange, None)

        # Check if dispatcher is ending the call
        end_phrases = ["help is on the way", "stay on the line", "units are being dispatched"]
        if any(phrase in dispatcher_text.lower() for phrase in end_phrases):
            logger.info("Dispatcher signaled end of call.")
            session.is_active = False
            break

        # Small delay to simulate real call pacing
        await asyncio.sleep(1.5)

        # Agent responds to the question
        agent_text = await get_agent_response(session, dispatcher_text)
        agent_exchange = CallExchange(speaker="agent", text=agent_text)
        session.exchanges.append(agent_exchange)

        # Generate TTS for agent's response
        audio = await generate_tts_audio(agent_text)
        agent_exchange.audio_url = "response.mp3" if audio else None

        await on_exchange(agent_exchange, audio)

        await asyncio.sleep(1.0)

    session.is_active = False
    logger.info(f"Call complete. {len(session.exchanges)} total exchanges.")
    return session.exchanges


def add_user_correction(session: CallSession, correction: str):
    """
    Add a user correction mid-call.
    The next agent response will incorporate this.
    """
    session.user_corrections.append(correction)
    logger.info(f"User correction added: {correction}")
