"""On-demand, character-specific speech synthesis for dialogue playback."""

import os
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field


router = APIRouter(prefix="/api/voice", tags=["voice"])

VoiceCharacterId = Literal[
    "vidalia", "andre", "menmesvento", "dasso", "seth", "syra", "alan", "veta", "narrator"
]

_VOICE_PROFILES: dict[str, tuple[str, float, str]] = {
    "vidalia": ("coral", 1.06, "A calm, mature woman with a light curiosity. Begin with distance; soften slightly on personal words. Let questions rise naturally."),
    "andre": ("echo", 1.12, "A grounded, warm mid-low voice. Speak like a field investigator giving practical advice: direct phrases, brief pauses, quiet concern."),
    "menmesvento": ("onyx", 0.96, "A weathered elder with a dry, low voice. Pause before a name or memory; let the weight of it show without dragging every syllable."),
    "dasso": ("cedar", 1.08, "An older authority with clipped, deliberate words. Keep restrained impatience beneath the calm; never shout or declaim."),
    "seth": ("ash", 1.05, "Low, guarded and a little breathy. Hesitate once before a difficult truth, then speak with cautious urgency."),
    "syra": ("shimmer", 1.16, "A young, clear voice with brisk curiosity. Use small, natural pitch changes on questions; stay grounded, not bubbly."),
    "alan": ("alloy", 1.08, "A close, precise voice heard by one person. Controlled and slightly detached, with subtle tension rather than a flat machine cadence."),
    "veta": ("fable", 1.0, "Soft and resonant, with spacious pauses and gentle uncertainty. Speak intimately, never like a booming deity."),
    "narrator": ("marin", 1.08, "An understated storyteller. Use conversational rhythm and a little warmth; avoid a newsreader cadence."),
}

_NATURAL_DELIVERY = (
    "Read the supplied Traditional Chinese text exactly, without adding or changing words. "
    "Speak as a person in a quiet conversation, with natural breathing and varied timing. "
    "Avoid a robotic beat, sing-song delivery, or exaggerated theatre. "
)


class SpeechRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    npc_id: VoiceCharacterId
    text: str = Field(min_length=1, max_length=2000)


@router.post("/speech", summary="Generate speech using the selected character voice")
async def generate_character_speech(request: SpeechRequest) -> Response:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail={"code": "VOICE_NOT_CONFIGURED", "message": "角色語音尚未設定 OPENAI_API_KEY。"},
        )

    voice, speed, instructions = _VOICE_PROFILES[request.npc_id]
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            upstream = await client.post(
                "https://api.openai.com/v1/audio/speech",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"),
                    "voice": voice,
                    "input": request.text,
                    "instructions": _NATURAL_DELIVERY + instructions,
                    "speed": speed,
                    "response_format": "mp3",
                },
            )
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail={"code": "VOICE_TIMEOUT", "message": "語音產生逾時，請稍後再試。"},
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail={"code": "VOICE_UPSTREAM_UNAVAILABLE", "message": "語音服務暫時無法連線。"},
        ) from exc

    if not upstream.is_success:
        raise HTTPException(
            status_code=502,
            detail={"code": "VOICE_GENERATION_FAILED", "message": "語音產生失敗，請稍後再試。"},
        )
    return Response(
        content=upstream.content,
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store", "X-Character-Voice": voice},
    )
