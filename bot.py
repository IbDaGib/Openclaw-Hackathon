"""
Emergency Triage Discord Bot — Main entry point.

Listens in #report-emergency for messages with image attachments,
creates a triage thread, runs vision analysis, and initiates
a simulated 911 call with live transcript.
"""

import io
import asyncio
import logging
from datetime import datetime, timezone

import discord
from discord.ext import commands

import config
import prompts
import triage_agent
import voice_pipeline

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("bot")

# ── Bot Setup ────────────────────────────────────────────────────────────────
intents = discord.Intents.default()
intents.message_content = True
intents.reactions = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Track active call sessions by thread ID
active_sessions: dict[int, voice_pipeline.CallSession] = {}

# Supported image MIME types
IMAGE_TYPES = {
    "image/jpeg": "image/jpeg",
    "image/png": "image/png",
    "image/gif": "image/gif",
    "image/webp": "image/webp",
}


@bot.event
async def on_ready():
    logger.info(f"✅ Bot online as {bot.user} (ID: {bot.user.id})")
    logger.info(f"   Listening in #{config.EMERGENCY_CHANNEL_NAME}")
    logger.info(f"   Connected to {len(bot.guilds)} guild(s)")


@bot.event
async def on_message(message: discord.Message):
    # Ignore bot's own messages
    if message.author == bot.user:
        return

    # ── Handle user corrections in active call threads ────────────────────
    if message.channel.id in active_sessions:
        session = active_sessions[message.channel.id]
        if session.is_active and message.content.strip():
            voice_pipeline.add_user_correction(session, message.content.strip())
            await message.channel.send(
                prompts.CALL_TRANSCRIPT_USER_OVERRIDE.format(text=message.content.strip())
            )
        return

    # ── Only process messages in the emergency channel ────────────────────
    if message.channel.name != config.EMERGENCY_CHANNEL_NAME:
        return

    # ── Must have at least one image attachment ───────────────────────────
    image_attachment = None
    for attachment in message.attachments:
        if attachment.content_type and attachment.content_type in IMAGE_TYPES:
            image_attachment = attachment
            break

    if not image_attachment:
        # No image — check if they typed something without an image
        if message.content.strip():
            await message.reply(
                "⚠️ Please attach a photo of the emergency along with your description. "
                "I need a visual to assess the scene.",
                mention_author=True,
            )
        return

    user_text = message.content.strip() or "No description provided."

    # ── Create a thread for this report ───────────────────────────────────
    timestamp = datetime.now(timezone.utc).strftime("%H:%M UTC")
    thread = await message.create_thread(
        name=prompts.THREAD_TITLE.format(timestamp=timestamp),
        auto_archive_duration=60,
    )
    await thread.send(prompts.THREAD_INTRO)

    # ── Download the image ────────────────────────────────────────────────
    try:
        image_bytes = await image_attachment.read()
        content_type = image_attachment.content_type
        logger.info(
            f"Received emergency report from {message.author} — "
            f"image: {image_attachment.filename} ({content_type}), "
            f"text: {user_text[:80]}..."
        )
    except Exception as e:
        logger.error(f"Failed to download image: {e}")
        await thread.send("❌ Failed to download the image. Please try again.")
        return

    # ── Run triage pipeline ───────────────────────────────────────────────
    try:
        analysis, report = await triage_agent.full_triage(
            image_bytes=image_bytes,
            image_content_type=content_type,
            user_text=user_text,
            location="Unknown — please provide an address below",
        )
    except Exception as e:
        logger.error(f"Triage pipeline failed: {e}", exc_info=True)
        await thread.send(
            "❌ Something went wrong during scene analysis. "
            "Please describe the emergency in text and I'll try again."
        )
        return

    # ── Post triage summary ───────────────────────────────────────────────
    if report.severity_level == "none":
        await thread.send(report.triage_summary)
        return

    confirm_msg = await thread.send(
        prompts.TRIAGE_CONFIRM.format(triage_summary=report.triage_summary)
    )
    # Add confirmation reactions
    await confirm_msg.add_reaction("✅")
    await confirm_msg.add_reaction("❌")

    # ── Wait for confirmation (✅ reaction or 60s timeout) ────────────────
    confirmed = await wait_for_confirmation(thread, confirm_msg, message.author)

    if not confirmed:
        await thread.send(
            "⏹️ Report cancelled. If this is still an emergency, "
            "please re-submit with corrections."
        )
        return

    # ── Initiate simulated call ───────────────────────────────────────────
    await thread.send(prompts.CALL_INITIATED)

    session = voice_pipeline.CallSession(
        call_script=report.call_script,
        dispatcher_context=report.dispatcher_context,
        location="Unknown — user has not provided an address",
        user_message=user_text,
    )
    active_sessions[thread.id] = session

    # Define the callback that posts each exchange to the thread
    async def on_exchange(
        exchange: voice_pipeline.CallExchange,
        audio_bytes: bytes | None,
    ):
        if exchange.speaker == "agent":
            text = prompts.CALL_TRANSCRIPT_AGENT.format(text=exchange.text)
        else:
            text = prompts.CALL_TRANSCRIPT_DISPATCH.format(text=exchange.text)

        # Post text transcript
        await thread.send(text)

        # Attach audio file if available (agent side only)
        if audio_bytes and exchange.speaker == "agent":
            audio_file = discord.File(
                io.BytesIO(audio_bytes),
                filename=f"agent_{len(session.exchanges)}.mp3",
            )
            await thread.send(file=audio_file)

    # ── Run the call ──────────────────────────────────────────────────────
    try:
        await voice_pipeline.run_call(session, on_exchange)
    except Exception as e:
        logger.error(f"Call simulation failed: {e}", exc_info=True)
        await thread.send("❌ The simulated call encountered an error.")
    finally:
        # Clean up
        del active_sessions[thread.id]
        await thread.send(prompts.CALL_ENDED)


async def wait_for_confirmation(
    thread: discord.Thread,
    confirm_msg: discord.Message,
    author: discord.User,
    timeout: float = 60.0,
) -> bool:
    """
    Wait for the user to react with ✅ or ❌, or timeout (auto-confirm).

    Returns True if confirmed, False if cancelled.
    """

    def check(reaction: discord.Reaction, user: discord.User):
        return (
            user == author
            and reaction.message.id == confirm_msg.id
            and str(reaction.emoji) in ("✅", "❌")
        )

    try:
        reaction, user = await bot.wait_for("reaction_add", timeout=timeout, check=check)
        if str(reaction.emoji) == "✅":
            await thread.send("✅ Confirmed. Preparing the call...")
            return True
        else:
            return False
    except asyncio.TimeoutError:
        await thread.send("⏱️ No response — auto-confirming and initiating call...")
        return True


# ── Entry Point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    config.validate()
    logger.info("Starting Emergency Triage Bot...")
    bot.run(config.DISCORD_BOT_TOKEN)
