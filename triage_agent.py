"""
Triage Agent — Vision analysis + structured report assembly.

This is the "brain" of the pipeline:
1. Takes an image + user text
2. Sends image to Claude for vision analysis
3. Assembles a structured triage report
4. Generates a 911 call script for the voice agent
"""

import json
import base64
import aiohttp
import logging
from dataclasses import dataclass

import config
import prompts

logger = logging.getLogger(__name__)


@dataclass
class VisionAnalysis:
    emergency_type: str
    severity: str
    scene_description: str
    caller_situation: str
    people_count: int
    people_conditions: list[str]
    hazards: list[str]
    environment_setting: str
    environment_details: str
    identifiers: list[str]
    confidence: float
    raw: dict

    @classmethod
    def from_json(cls, data: dict) -> "VisionAnalysis":
        people = data.get("people", {})
        env = data.get("environment", {})
        return cls(
            emergency_type=data.get("emergency_type", "other"),
            severity=data.get("severity", "minor"),
            scene_description=data.get("scene_description", "Unable to assess scene."),
            caller_situation=data.get("caller_situation", "unknown"),
            people_count=people.get("count", 0),
            people_conditions=people.get("conditions", []),
            hazards=data.get("hazards", []),
            environment_setting=env.get("setting", "unknown"),
            environment_details=env.get("details", ""),
            identifiers=data.get("identifiers", []),
            confidence=data.get("confidence", 0.0),
            raw=data,
        )


@dataclass
class TriageReport:
    triage_summary: str
    call_script: str
    dispatcher_context: str
    severity_level: str
    recommended_services: list[str]
    raw: dict


async def _call_claude(system: str, messages: list[dict], max_tokens: int = 1500) -> str:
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
            # Extract text from content blocks
            text_parts = [
                block["text"]
                for block in data.get("content", [])
                if block.get("type") == "text"
            ]
            return "\n".join(text_parts)


def _parse_json_response(text: str) -> dict:
    """Safely parse JSON from Claude's response, stripping markdown fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        # Remove ```json ... ``` wrapper
        lines = cleaned.split("\n")
        lines = [l for l in lines if not l.strip().startswith("```")]
        cleaned = "\n".join(lines)
    return json.loads(cleaned)


async def analyze_image(image_bytes: bytes, image_content_type: str, user_text: str) -> VisionAnalysis:
    """
    Send an image to Claude for emergency scene analysis.

    Args:
        image_bytes: Raw bytes of the uploaded image
        image_content_type: MIME type (image/jpeg, image/png, etc.)
        user_text: The user's accompanying text message

    Returns:
        VisionAnalysis dataclass with structured scene data
    """
    b64_image = base64.b64encode(image_bytes).decode("utf-8")

    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": image_content_type,
                        "data": b64_image,
                    },
                },
                {
                    "type": "text",
                    "text": f"The person reporting this emergency wrote: \"{user_text}\"\n\nAnalyze the image and their description. Respond with the JSON assessment.",
                },
            ],
        }
    ]

    logger.info("Sending image to Claude for vision analysis...")
    response_text = await _call_claude(prompts.VISION_ANALYSIS, messages)
    data = _parse_json_response(response_text)
    logger.info(f"Vision analysis complete: type={data.get('emergency_type')}, severity={data.get('severity')}")

    return VisionAnalysis.from_json(data)


async def build_triage_report(
    analysis: VisionAnalysis,
    user_text: str,
    location: str = "Unknown — user has not provided an address",
) -> TriageReport:
    """
    Build a triage report and 911 call script from the vision analysis.

    Args:
        analysis: VisionAnalysis from analyze_image()
        user_text: Original user message
        location: User-provided location or "Unknown"

    Returns:
        TriageReport with summary, call script, and dispatcher context
    """
    context_message = (
        f"SCENE ANALYSIS:\n{json.dumps(analysis.raw, indent=2)}\n\n"
        f"USER'S ORIGINAL MESSAGE:\n{user_text}\n\n"
        f"LOCATION:\n{location}\n\n"
        "Generate the triage report and 911 call script."
    )

    messages = [{"role": "user", "content": context_message}]

    logger.info("Building triage report...")
    response_text = await _call_claude(prompts.TRIAGE_REPORT, messages)
    data = _parse_json_response(response_text)

    return TriageReport(
        triage_summary=data.get("triage_summary", "Unable to generate summary."),
        call_script=data.get("call_script", ""),
        dispatcher_context=data.get("dispatcher_context", ""),
        severity_level=data.get("severity_level", "unknown"),
        recommended_services=data.get("recommended_services", []),
        raw=data,
    )


async def full_triage(
    image_bytes: bytes,
    image_content_type: str,
    user_text: str,
    location: str = "Unknown",
) -> tuple[VisionAnalysis, TriageReport]:
    """
    Run the full triage pipeline: image analysis → report generation.

    Returns:
        Tuple of (VisionAnalysis, TriageReport)
    """
    analysis = await analyze_image(image_bytes, image_content_type, user_text)

    if analysis.emergency_type == "other" and analysis.confidence < 0.3:
        # Not an emergency — return analysis with an empty report
        return analysis, TriageReport(
            triage_summary=prompts.NO_EMERGENCY_DETECTED,
            call_script="",
            dispatcher_context="",
            severity_level="none",
            recommended_services=[],
            raw={},
        )

    report = await build_triage_report(analysis, user_text, location)
    return analysis, report
