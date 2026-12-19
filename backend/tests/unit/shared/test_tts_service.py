"""Unit tests for TTSService payload construction and S3/MinIO audio caching."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.shared.infrastructure.tts_service import (
    DEFAULT_AUDIO_REPETITION_PENALTY,
    DEFAULT_AUDIO_TEMPERATURE,
    DEFAULT_AUDIO_TOPK,
    DEFAULT_AUDIO_TOPP,
    DEFAULT_CFG_SCALE,
    DEFAULT_MODEL,
    DEFAULT_NORMALIZE_TEXT,
    DEFAULT_RESPONSE_FORMAT,
    DEFAULT_SPEED,
    DEFAULT_VOICE,
    TTSService,
    TTSServiceError,
)


def test_tts_service_payload_construction() -> None:
    service = TTSService()
    payload = service.build_payload("Xin chào")

    assert payload["input"] == "Xin chào"
    assert payload["model"] == DEFAULT_MODEL
    assert payload["voice"] == DEFAULT_VOICE
    assert payload["response_format"] == DEFAULT_RESPONSE_FORMAT
    assert payload["speed"] == DEFAULT_SPEED
    assert payload["normalize_text"] == DEFAULT_NORMALIZE_TEXT
    assert payload["cfg_scale"] == DEFAULT_CFG_SCALE
    assert payload["audio_temperature"] == DEFAULT_AUDIO_TEMPERATURE
    assert payload["audio_topk"] == DEFAULT_AUDIO_TOPK
    assert payload["audio_topp"] == DEFAULT_AUDIO_TOPP
    assert payload["audio_repetition_penalty"] == DEFAULT_AUDIO_REPETITION_PENALTY


def test_tts_service_empty_input_raises_error() -> None:
    service = TTSService()
    with pytest.raises(TTSServiceError) as exc_info:
        asyncio.run(service.synthesize(""))
    assert "cannot be empty" in str(exc_info.value)


def test_tts_service_synthesize_with_cache_hit() -> None:
    service = TTSService()
    minio_mock = MagicMock()
    minio_mock.get_file_bytes = AsyncMock(return_value=b"CACHED_AUDIO_FROM_MINIO")
    service.synthesize = AsyncMock()  # type: ignore[method-assign]

    result = asyncio.run(
        service.synthesize_with_cache(
            text="Xin chào",
            cache_key="tts/users/user_1_checkin.wav",
            minio_service=minio_mock,
        )
    )

    assert result == b"CACHED_AUDIO_FROM_MINIO"
    minio_mock.get_file_bytes.assert_called_once_with(
        "tts/users/user_1_checkin.wav"
    )
    service.synthesize.assert_not_called()


def test_tts_service_synthesize_with_cache_miss() -> None:
    service = TTSService()
    minio_mock = MagicMock()
    minio_mock.get_file_bytes = AsyncMock(return_value=None)
    minio_mock.upload_file = AsyncMock(return_value="https://minio/tts.wav")
    service.synthesize = AsyncMock(return_value=b"FRESH_GENERATED_TTS_BYTES")  # type: ignore[method-assign]

    result = asyncio.run(
        service.synthesize_with_cache(
            text="Xin chào",
            cache_key="tts/users/user_1_checkin.wav",
            minio_service=minio_mock,
        )
    )

    assert result == b"FRESH_GENERATED_TTS_BYTES"
    minio_mock.get_file_bytes.assert_called_once_with(
        "tts/users/user_1_checkin.wav"
    )
    service.synthesize.assert_called_once_with("Xin chào")
    minio_mock.upload_file.assert_called_once()
