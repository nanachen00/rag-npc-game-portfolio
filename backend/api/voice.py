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
    "vidalia": ("coral", 0.92, "Speak clearly and calmly, with a bright, composed feminine tone."),
    "andre": ("echo", 0.98, "Speak steadily and warmly, with a grounded, reliable masculine tone."),
    "menmesvento": ("onyx", 0.82, "Speak slowly, with a low, weathered, reflective tone."),
    "dasso": ("cedar", 0.9, "Speak with a firm, weighty, authoritative tone."),
    "seth": ("ash", 0.92, "Speak quietly and cautiously, with restrained tension."),
    "syra": ("shimmer", 1.02, "Speak clearly and thoughtfully, with a youthful, calm tone."),
    "alan": ("alloy", 0.94, "Speak softly and precisely, as a calm voice in the protagonist's mind."),
    "veta": ("fable", 0.82, "Speak slowly and ethereally, with an otherworldly, ageless tone."),
    "narrator": ("marin", 0.96, "Narrate clearly and evenly, with a composed storytelling tone."),
}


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
                    "instructions": instructions,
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
