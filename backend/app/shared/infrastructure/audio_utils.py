"""Audio utility functions for processing, converting and downsampling WAV files."""

from __future__ import annotations

import io
import struct
import wave

from loguru import logger


def _convert_to_mono(
    src_samples: tuple[int, ...], n_channels: int, n_frames: int
) -> list[int] | None:
    if n_channels == 2:
        return [
            (src_samples[i * 2] + src_samples[i * 2 + 1]) // 2
            for i in range(n_frames)
        ]
    if n_channels == 1:
        return list(src_samples)
    logger.warning(f"Unsupported channel count {n_channels}")
    return None


def _resample_samples(
    mono_samples: list[int],
    src_rate: int,
    target_rate: float,
    speed: float,
) -> list[int]:
    effective_speed = max(0.5, min(3.0, speed))
    ratio = (src_rate / target_rate) * effective_speed
    if ratio == 1.0 and src_rate == target_rate:
        return mono_samples
    out_frames = int(len(mono_samples) / (ratio if ratio > 0 else 1.0))
    total_mono = len(mono_samples)
    resampled: list[int] = []
    for i in range(out_frames):
        src_pos = i * ratio
        idx = int(src_pos)
        frac = src_pos - idx
        if idx + 1 < total_mono:
            sample = int(
                mono_samples[idx] * (1.0 - frac)
                + mono_samples[idx + 1] * frac
            )
        elif idx < total_mono:
            sample = mono_samples[idx]
        else:
            break
        resampled.append(sample)
    return resampled


def _normalize_samples(samples: list[int]) -> tuple[list[int], int]:
    max_val = max((abs(sample) for sample in samples), default=0)
    if 0 < max_val < 29000:
        scale = 29000.0 / max_val
        return [int(sample * scale) for sample in samples], max_val
    return samples, max_val


def _encode_wav(
    samples: list[int], target_rate: float, target_bits: int
) -> bytes:
    out_io = io.BytesIO()
    with wave.open(out_io, "wb") as writer:
        writer.setnchannels(1)
        writer.setframerate(target_rate)
        if target_bits == 8:
            writer.setsampwidth(1)
            packed_8bit = bytearray(len(samples))
            for idx, sample in enumerate(samples):
                boosted = int(sample * 1.8)
                clamped_16 = max(-32768, min(32767, boosted))
                val_8 = (clamped_16 + 32768) >> 8
                packed_8bit[idx] = max(0, min(255, val_8))
            writer.writeframes(bytes(packed_8bit))
        else:
            writer.setsampwidth(2)
            clamped_list = [
                max(-32768, min(32767, sample)) for sample in samples
            ]
            writer.writeframes(
                struct.pack(f"<{len(clamped_list)}h", *clamped_list)
            )
    return out_io.getvalue()


def downsample_wav_to_16k_mono(
    wav_bytes: bytes,
    target_rate: float = 16000,
    target_bits: int = 8,
    speed: float = 1.0,
) -> bytes:
    """Downsample and speed-adjust a PCM WAV stream to 16kHz mono."""
    if not wav_bytes or len(wav_bytes) < 44:
        return wav_bytes
    try:
        with wave.open(io.BytesIO(wav_bytes), "rb") as reader:
            n_channels = reader.getnchannels()
            sampwidth = reader.getsampwidth()
            src_rate = reader.getframerate()
            n_frames = reader.getnframes()
            raw_data = reader.readframes(n_frames)
    except (wave.Error, OSError, ValueError) as exc:
        logger.error(f"Failed to read WAV audio: {exc}")
        return wav_bytes

    if sampwidth != 2:
        logger.debug(f"Audio sampwidth is {sampwidth}, skipping downsampling.")
        return wav_bytes

    try:
        src_samples = struct.unpack(f"<{n_frames * n_channels}h", raw_data)
    except struct.error as exc:
        logger.error(f"Failed to unpack WAV samples: {exc}")
        return wav_bytes

    mono_samples = _convert_to_mono(src_samples, n_channels, n_frames)
    if mono_samples is None:
        return wav_bytes
    resampled = _resample_samples(mono_samples, src_rate, target_rate, speed)
    normalized, max_val = _normalize_samples(resampled)
    out_bytes = _encode_wav(normalized, target_rate, target_bits)
    logger.info(
        f"Downsampled audio: {src_rate}Hz/{sampwidth * 8}bit "
        f"({n_channels}ch, {len(wav_bytes)}B) -> "
        f"{target_rate}Hz/{target_bits}bit "
        f"(1ch, {len(out_bytes)}B, peak={max_val})"
    )
    return out_bytes


__all__ = ["downsample_wav_to_16k_mono"]
