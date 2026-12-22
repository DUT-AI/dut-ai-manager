import React, { useMemo, useState } from 'react';
import dayjs from 'dayjs';
import type {
  ParticipantResponse,
  UpdateParticipantStatusPayload,
  EvaluationResponse,
  MeetingOverallEvaluationResponse,
} from '../types/meeting.types';
import { AttendanceStatus, PunctualityStatus } from '../types/meeting.types';
import {
  useMeetingDetail,
  useUpdateParticipantStatus,
  useMeetingEvaluationSummary,
  useMySubmittedEvaluation,
} from '../hooks/useMeetings';
import { useMeetingPermissions } from '../hooks/useMeetingPermissions';
import { useAuth } from '@/features/auth/context/authContextState';
import { MeetingBatchCheckInBanner } from './MeetingBatchCheckInBanner';
import { EditParticipantStatusModal } from './EditParticipantStatusModal';
import { EvaluationDetailModal } from './EvaluationDetailModal';
import {
  EvaluationProgressFilterBar,
  TraineeEvaluationCard,
  TrainerListTable,
  TraineeListTable,
  ParticipantMobileList,
} from './participants';

interface Props {
  meetingId: number;
  onOpenTraineeEvaluation?: () => void;
  onOpenOverallEvaluation?: () => void;
  overallEval?: MeetingOverallEvaluationResponse | null;
}

export const MeetingParticipantsTab: React.FC<Props> = ({
  meetingId,
  onOpenTraineeEvaluation,
  onOpenOverallEvaluation,
  overallEval,
}) => {
  const { data: meeting, refetch } = useMeetingDetail(meetingId);
  const { user } = useAuth();

  // Local Modal States
  const [editingParticipant, setEditingParticipant] = useState<ParticipantResponse | null>(null);
  const [isEditStatusModalOpen, setIsEditStatusModalOpen] = useState(false);
  const [evalFilter, setEvalFilter] = useState<'all' | 'unrated' | 'rated'>('all');
  const [selectedEvaluation, setSelectedEvaluation] = useState<EvaluationResponse | null>(null);
  const [isEvaluationDetailModalOpen, setIsEvaluationDetailModalOpen] = useState(false);

  const updateParticipantStatusMutation = useUpdateParticipantStatus();

  const currentUserId = user?.id;
  const {
    canManage,
    isAssignedTrainer,
    canViewEvaluationSummary,
    canEvaluateTrainer,
    isTrainee,
  } = useMeetingPermissions(meeting);

  const { data: evalSummary } = useMeetingEvaluationSummary(
    meetingId,
    Boolean(meeting?.enable_evaluation) && canViewEvaluationSummary
  );

  const { data: mySubmittedEval } = useMySubmittedEvaluation(
    meetingId,
    Boolean(meeting?.enable_evaluation) && isTrainee
  );

  const isEnded = meeting ? dayjs().isAfter(dayjs(meeting.end_time)) : false;
  const trainerParticipants = meeting?.trainers || [];
  const traineeParticipants = useMemo(
    () => meeting?.trainees || [],
    [meeting?.trainees]
  );
  const totalParticipants = trainerParticipants.length + traineeParticipants.length;

  // Build evaluation mappings & count stats cho học viên
  const {
    traineeEvalsByReviewerId,
    myEvalForTrainer,
    activeTrainees,
    traineeEvaluatedCount,
  } = useMemo(() => {
    const traineeMap = new Map<number, EvaluationResponse>();

    if (evalSummary?.evaluations) {
      evalSummary.evaluations.forEach((e) => {
        if (e.evaluation_type === 'TRAINEE_TO_TRAINER' && e.reviewer_id) {
          traineeMap.set(e.reviewer_id, e);
        }
      });
    }

    const activeList = traineeParticipants.filter(
      (p) =>
        p.attendance_status !== AttendanceStatus.ABSENT &&
        p.punctuality_status !== PunctualityStatus.ABSENT_EXCUSED
    );

    const traineeCount = activeList.filter((p) => traineeMap.has(p.user_id)).length;

    const myEval =
      mySubmittedEval ||
      evalSummary?.my_evaluation ||
      (currentUserId ? traineeMap.get(currentUserId) : null);

    return {
      traineeEvalsByReviewerId: traineeMap,
      myEvalForTrainer: myEval,
      activeTrainees: activeList,
      traineeEvaluatedCount: traineeCount,
    };
  }, [evalSummary, mySubmittedEval, traineeParticipants, currentUserId]);

  if (!meeting) return null;

  const handleUpdateStatus = async (payload: UpdateParticipantStatusPayload) => {
    if (!editingParticipant) return;
    await updateParticipantStatusMutation.mutateAsync({
      meetingId: meeting.id,
      userId: editingParticipant.user_id,
      payload,
    });
    refetch();
  };

  // Filter trainees based on evaluation filter (chỉ áp dụng khi có quyền xem báo cáo đánh giá)
  const filteredTrainees = traineeParticipants.filter((p) => {
    if (!meeting.enable_evaluation || !canViewEvaluationSummary || evalFilter === 'all') {
      return true;
    }
    const isEvaluated = traineeEvalsByReviewerId.has(p.user_id);
    if (evalFilter === 'rated') return isEvaluated;
    if (evalFilter === 'unrated') {
      const isAbsent =
        p.attendance_status === AttendanceStatus.ABSENT ||
        p.punctuality_status === PunctualityStatus.ABSENT_EXCUSED;
      return !isEvaluated && !isAbsent;
    }
    return true;
  });

  const totalActiveTrainees = activeTrainees.length;
  const unratedCount = Math.max(0, totalActiveTrainees - traineeEvaluatedCount);

  const handleViewEvaluation = (evaluation: EvaluationResponse) => {
    setSelectedEvaluation(evaluation);
    setIsEvaluationDetailModalOpen(true);
  };

  return (
    <div className="space-y-6">
      {/* Batch Check-in Banner */}
      <MeetingBatchCheckInBanner meetingId={meetingId} />

      {/* Trainee Banner for Self-Evaluation (chỉ hiện với học viên đã check-in hoặc đã gửi đánh giá) */}
      {meeting.enable_evaluation && isTrainee && (canEvaluateTrainer || Boolean(myEvalForTrainer)) && (
        <TraineeEvaluationCard
          myEvalForTrainer={myEvalForTrainer}
          onOpenTraineeEval={onOpenTraineeEvaluation || (() => {})}
        />
      )}

      {/* Section 1: Bảng Giảng viên / Người phụ trách (Desktop) */}
      <div className="hidden md:block mt-3">
        <TrainerListTable
          meeting={meeting}
          trainers={trainerParticipants}
          currentUserId={currentUserId}
          canManage={canManage}
          isEnded={isEnded}
          traineeEvalsByReviewerId={traineeEvalsByReviewerId}
          onEditStatus={(p) => {
            setEditingParticipant(p);
            setIsEditStatusModalOpen(true);
          }}
        />
      </div>

      {/* Section 2: Bộ lọc & Bảng Học viên (Desktop) */}
      <div className="hidden md:block space-y-4">
        {meeting.enable_evaluation && canViewEvaluationSummary && (
          <EvaluationProgressFilterBar
            totalParticipants={totalParticipants}
            totalActiveTrainees={totalActiveTrainees}
            traineeEvaluatedCount={traineeEvaluatedCount}
            unratedCount={unratedCount}
            evalFilter={evalFilter}
            onFilterChange={setEvalFilter}
          />
        )}

        <TraineeListTable
          meeting={meeting}
          trainees={filteredTrainees}
          currentUserId={currentUserId}
          canManage={canManage}
          isAssignedTrainer={isAssignedTrainer}
          canViewEvaluationSummary={canViewEvaluationSummary}
          isEnded={isEnded}
          traineeEvalsByReviewerId={traineeEvalsByReviewerId}
          onOpenOverallEvaluation={onOpenOverallEvaluation}
          overallEval={overallEval}
          onViewEvaluation={canViewEvaluationSummary ? handleViewEvaluation : undefined}
          onEditStatus={(p) => {
            setEditingParticipant(p);
            setIsEditStatusModalOpen(true);
          }}
        />
      </div>

      {/* Mobile: Danh sách phân chia 2 nhóm */}
      <div className="block md:hidden">
        <ParticipantMobileList
          meeting={meeting}
          trainers={trainerParticipants}
          trainees={filteredTrainees}
          currentUserId={currentUserId}
          canManage={canManage}
          isAssignedTrainer={isAssignedTrainer}
          canViewEvaluationSummary={canViewEvaluationSummary}
          isEnded={isEnded}
          traineeEvalsByReviewerId={traineeEvalsByReviewerId}
          onOpenOverallEvaluation={onOpenOverallEvaluation}
          overallEval={overallEval}
          onViewEvaluation={canViewEvaluationSummary ? handleViewEvaluation : undefined}
          onEditStatus={(p) => {
            setEditingParticipant(p);
            setIsEditStatusModalOpen(true);
          }}
        />
      </div>

      {/* Modals with isolated open states */}
      {canManage && (
        <EditParticipantStatusModal
          open={isEditStatusModalOpen}
          participant={editingParticipant}
          onClose={() => {
            setIsEditStatusModalOpen(false);
            setEditingParticipant(null);
          }}
          onSubmit={handleUpdateStatus}
          loading={updateParticipantStatusMutation.isPending}
        />
      )}

      {canViewEvaluationSummary && (
        <EvaluationDetailModal
          open={isEvaluationDetailModalOpen}
          evaluation={selectedEvaluation}
          onClose={() => {
            setIsEvaluationDetailModalOpen(false);
            setSelectedEvaluation(null);
          }}
        />
      )}
    </div>
  );
};
