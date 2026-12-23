"""CheckInWithCardCommandHandler — ESP32 card check-in with cached TTS response."""

from __future__ import annotations

from datetime import UTC, datetime

from loguru import logger

from app.meeting.application.ports import (
    MeetingRepositoryPort,
    ParticipantRepositoryPort,
)
from app.meeting.application.sse_broker import SseBroker
from app.meeting.domain.value_objects import AttendanceStatus, CheckInMethod
from app.shared.domain.datetime_types import ensure_utc
from app.shared.domain.unit_of_work import AsyncUnitOfWork
from app.shared.infrastructure.audio_utils import downsample_wav_to_16k_mono
from app.shared.infrastructure.minio_service import MinioService
from app.shared.infrastructure.tts_service import TTSService, TTSServiceError
from app.user.contracts import UserQueryPort


class CheckInWithCardCommandHandler:
    def __init__(
        self,
        meeting_repo: MeetingRepositoryPort,
        participant_repo: ParticipantRepositoryPort,
        uow: AsyncUnitOfWork,
        user_query: UserQueryPort,
        tts_service: TTSService,
        minio_service: MinioService,
        sse_broker: SseBroker,
    ) -> None:
        self._meeting_repo = meeting_repo
        self._participant_repo = participant_repo
        self._uow = uow
        self._user_query = user_query
        self._tts = tts_service
        self._minio = minio_service
        self._sse = sse_broker

    async def execute(self, card_code: str) -> tuple[str, bytes]:
        version_cache = "9"
        code = (card_code or "").strip()
        if not code:
            msg = "Mã thẻ không hợp lệ"
            audio = await self._synthesize_message(
                msg, cache_key="tts/system/invalid_card.wav"
            )
            return msg, audio

        user = await self._user_query.get_summary_by_card_code(code)
        if user is None:
            msg = code
            audio = await self._synthesize_message(
                "Hãy đăng ký thẻ trên hệ thống với code hiển thị ở màn hình",
                cache_key=f"tts/system/card_not_registered_v{version_cache}.wav",
            )
            return msg, audio

        uid = user.id
        now = datetime.now(UTC)

        participant = await self._participant_repo.find_check_in_participation(
            uid, now, early_window_minutes=30
        )
        if participant is None or participant.meeting_id is None:
            msg = "không có buổi họp nào trong vòng 30 phút"
            text = (
                f"Xin chào {user.name}, hiện tại bạn không có buổi họp nào "
                "trong vòng 30 phút"
            )
            audio = await self._synthesize_message(
                text,
                cache_key=f"tts/users/user_{uid}_no_meeting_v{version_cache}.wav",
            )
            return msg, audio

        meeting = await self._meeting_repo.get_by_id(participant.meeting_id)
        if meeting is None:
            msg = "không tìm thấy thông tin buổi họp"
            text = f"Xin chào {user.name}, không tìm thấy thông tin buổi họp"
            audio = await self._synthesize_message(
                text,
                cache_key=f"tts/users/user_{uid}_no_meeting_v{version_cache}.wav",
            )
            return msg, audio

        current = meeting.participant_for(uid)
        if current is not None and current.attendance_status in (
            AttendanceStatus.CHECKED_IN,
            AttendanceStatus.CHECKED_OUT,
        ):
            msg = "bạn đã điểm danh cho buổi họp rồi"
            text = f"Xin chào {user.name}, bạn đã điểm danh cho buổi họp rồi"
            audio = await self._synthesize_message(
                text,
                cache_key=f"tts/users/user_{uid}_already_checked_in_v{version_cache}.wav",
            )
            return msg, audio

        async with self._uow:
            meeting = await self._meeting_repo.get_by_id(
                participant.meeting_id, for_update=True
            )
            if meeting is None:
                msg = "không tìm thấy thông tin buổi họp"
                return msg, await self._synthesize_message(msg)
            checked_participant, success, err_msg = meeting.check_in(
                uid,
                now,
                method=CheckInMethod.CARD,
                idempotency_key=None,
            )
            if not success:
                msg = f"Xin chào {user.name}, {err_msg}"
                audio = await self._synthesize_message(msg)
                return msg, audio
            await self._meeting_repo.save(meeting)
            self._uow.track(meeting, aggregate_type="meeting")
            await self._uow.commit()

        await self._sse.broadcast_event(
            event_type="CHECK_IN",
            meeting_id=participant.meeting_id,
            user_id=uid,
            occurred_at=ensure_utc(
                checked_participant.check_in_at or now
            ).isoformat(),
        )

        msg = "bạn đã điểm danh thành công"
        text = f"Xin chào {user.name}, bạn đã điểm danh thành công"
        audio = await self._synthesize_message(
            text,
            cache_key=f"tts/users/user_{uid}_checkin_v{version_cache}.wav",
        )
        return msg, audio

    async def _synthesize_message(
        self, text: str, cache_key: str | None = None
    ) -> bytes:
        try:
            if cache_key:
                audio_bytes = await self._tts.synthesize_with_cache(
                    text=text,
                    cache_key=cache_key,
                    minio_service=self._minio,
                )
                if audio_bytes:
                    audio_bytes = downsample_wav_to_16k_mono(
                        audio_bytes, target_rate=11025, target_bits=8, speed=1.0
                    )
                return audio_bytes
            raw_audio = await self._tts.synthesize(text=text)
            if raw_audio:
                return downsample_wav_to_16k_mono(
                    raw_audio, target_rate=11025, target_bits=8, speed=1.0
                )
            return raw_audio
        except (
            TTSServiceError,
            OSError,
            RuntimeError,
            TimeoutError,
            ValueError,
        ) as exc:
            logger.error(f"Failed to synthesize speech for message '{text}': {exc}")
            return b""


__all__ = ["CheckInWithCardCommandHandler"]
