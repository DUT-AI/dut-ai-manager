import { useMemo } from 'react';
import { useAuth } from '@/features/auth/context/authContextState';
import {
  AttendanceStatus,
  type MeetingDetailResponse,
  type ParticipantResponse,
} from '../types/meeting.types';

export interface MeetingPermissions {
  /** Admin / meeting:manage hoặc người tạo buổi học: sửa, xóa, bật đánh giá, điểm danh thủ công */
  canManage: boolean;
  /** Chỉ Trainer được phân công của buổi học này: gửi/cập nhật đánh giá tổng quan buổi học */
  isAssignedTrainer: boolean;
  /** Chỉ Admin / meeting:manage: xem tab Báo cáo Đánh giá & thống kê đánh giá */
  canViewEvaluationSummary: boolean;
  /** Admin / meeting:manage hoặc Trainer được phân công: xem phiếu đánh giá tổng quan */
  canViewOverallEvaluation: boolean;
  /** Học viên của buổi học đã check-in/check-out khi đánh giá đang mở */
  canEvaluateTrainer: boolean;
  isTrainee: boolean;
  isCreator: boolean;
  myParticipantRecord: ParticipantResponse | null;
  currentUserId: number | undefined;
}

export function useMeetingPermissions(
  meeting: MeetingDetailResponse | null | undefined
): MeetingPermissions {
  const { user, hasPermission } = useAuth();
  const currentUserId = user?.id;

  return useMemo(() => {
    if (!meeting || !currentUserId) {
      return {
        canManage: false,
        isAssignedTrainer: false,
        canViewEvaluationSummary: false,
        canViewOverallEvaluation: false,
        canEvaluateTrainer: false,
        isTrainee: false,
        isCreator: false,
        myParticipantRecord: null,
        currentUserId,
      };
    }

    const isCreator =
      meeting.created_by != null && Number(currentUserId) === Number(meeting.created_by);
    const isAssignedTrainer = (meeting.trainers || []).some(
      (t) => Number(t.user_id) === Number(currentUserId)
    );
    const canManageMeeting = hasPermission('meeting:manage');

    const canManage = Boolean(isCreator || canManageMeeting);
    const canViewEvaluationSummary = Boolean(canManageMeeting);
    const canViewOverallEvaluation = Boolean(canManageMeeting || isAssignedTrainer);

    const myParticipantRecord =
      (meeting.trainees || []).find((p) => Number(p.user_id) === Number(currentUserId)) || null;
    const isTrainee = Boolean(myParticipantRecord);
    const hasCheckedIn =
      myParticipantRecord?.attendance_status === AttendanceStatus.CHECKED_IN ||
      myParticipantRecord?.attendance_status === AttendanceStatus.CHECKED_OUT;

    const isEvaluationOpen = Boolean(meeting.enable_evaluation);
    const canEvaluateTrainer = isTrainee && hasCheckedIn && isEvaluationOpen;

    return {
      canManage,
      isAssignedTrainer,
      canViewEvaluationSummary,
      canViewOverallEvaluation,
      canEvaluateTrainer,
      isTrainee,
      isCreator,
      myParticipantRecord,
      currentUserId,
    };
  }, [meeting, currentUserId, hasPermission]);
}
