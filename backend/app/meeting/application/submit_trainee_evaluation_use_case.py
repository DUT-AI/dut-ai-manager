from datetime import UTC, datetime

from app.meeting.domain.entity import EvaluationScoreItem, MeetingEvaluation
from app.meeting.domain.value_objects import AttendanceStatus, EvaluationType
from app.meeting.infrastructure.repository import (
    MeetingEvaluationRepository,
    MeetingRepository,
)
from app.shared.application.response import BadRequestException
from app.shared.domain.event_bus import EventBus


class SubmitTraineeEvaluationUseCase:
    """Trainee gửi đánh giá dành cho Trainer của buổi học (có tùy chọn ẩn danh)."""

    def __init__(
        self,
        meeting_repo: MeetingRepository,
        evaluation_repo: MeetingEvaluationRepository,
        event_bus: type[EventBus] = EventBus,
    ):
        self.meeting_repo = meeting_repo
        self.evaluation_repo = evaluation_repo
        self.event_bus = event_bus

    async def execute(
        self,
        meeting_id: int,
        reviewer_id: int,
        target_user_id: int | None,
        scores_data: list[dict],
        is_anonymous: bool = False,
        feedback_text: str | None = None,
    ) -> MeetingEvaluation:
        # 1. Kiểm tra Buổi học
        meeting = self.meeting_repo.get_by_id(meeting_id)
        if not meeting:
            raise BadRequestException("Không tìm thấy buổi học", status_code=404)

        now = datetime.now(UTC)
        is_open, msg = meeting.is_evaluation_open(now)
        if not is_open:
            raise BadRequestException(msg)

        resolved_target_id = self._resolve_target_trainer_id(
            meeting=meeting,
            reviewer_id=reviewer_id,
            target_user_id=target_user_id,
        )

        # 2. Kiểm tra Trainee (người đánh giá) có tham gia không
        participant = next(
            (p for p in meeting.participants if p.user_id == reviewer_id),
            None,
        )
        if not participant:
            raise BadRequestException("Bạn không thuộc danh sách tham gia buổi học này")

        if participant.attendance_status not in (
            AttendanceStatus.CHECKED_IN,
            AttendanceStatus.CHECKED_OUT,
        ):
            raise BadRequestException(
                "Bạn chỉ có thể đánh giá khi đã tham gia buổi học thực tế"
            )

        # 3. Tạo mới hoặc Cập nhật đánh giá
        score_items = [
            EvaluationScoreItem(
                criteria_code=item["criteria_code"],
                score=item["score"],
            )
            for item in scores_data
        ]

        existing = self.evaluation_repo.get_by_meeting_and_users(
            meeting_id=meeting_id,
            reviewer_id=reviewer_id,
            target_user_id=resolved_target_id,
        )
        if existing:
            existing.scores = score_items
            existing.feedback_text = feedback_text
            existing.is_anonymous = is_anonymous
            existing.calculate_average()
            existing.updated_at = now
            saved = self.evaluation_repo.save(existing)
            return saved

        # 4. Tạo entity và tính điểm
        eval_entity = MeetingEvaluation(
            meeting_id=meeting_id,
            reviewer_id=reviewer_id,
            target_user_id=resolved_target_id,
            evaluation_type=EvaluationType.TRAINEE_TO_TRAINER,
            is_anonymous=is_anonymous,
            scores=score_items,
            feedback_text=feedback_text,
            created_at=now,
            updated_at=now,
        )
        eval_entity.calculate_average()

        saved = self.evaluation_repo.save(eval_entity)
        return saved

    @staticmethod
    def _resolve_target_trainer_id(
        meeting, reviewer_id: int, target_user_id: int | None
    ) -> int:
        trainers = meeting.trainers
        if not trainers:
            raise BadRequestException(
                "Buổi học này không có Trainer phụ trách để đánh giá"
            )

        if target_user_id is not None and reviewer_id == target_user_id:
            raise BadRequestException("Không thể tự đánh giá chính mình")

        if target_user_id is not None:
            if not meeting.is_trainer(target_user_id):
                raise BadRequestException(
                    "Người được đánh giá không phải là Trainer của buổi học này"
                )
            resolved_target_id = target_user_id
        elif len(trainers) == 1:
            resolved_target_id = trainers[0].user_id
        else:
            raise BadRequestException(
                "Buổi học có nhiều Trainer phụ trách, vui lòng chỉ định Trainer cần đánh giá"
            )

        if reviewer_id == resolved_target_id:
            raise BadRequestException("Không thể tự đánh giá chính mình")

        return resolved_target_id
