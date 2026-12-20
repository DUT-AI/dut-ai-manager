import React, { useMemo } from 'react';
import { Tooltip } from 'antd';
import { StarFilled, StarOutlined } from '@ant-design/icons';
import { useAuth } from '@/features/auth/context/authContextState';
import { useMeetingOverallEvaluation } from '../hooks/useMeetings';
import type { MeetingResponse } from '../types/meeting.types';

interface Props {
  meeting: MeetingResponse;
  onEvaluate: (meeting: MeetingResponse) => void;
  compact?: boolean;
}

export const MeetingQuickEvalButton: React.FC<Props> = ({ meeting, onEvaluate, compact }) => {
  const { user, hasPermission } = useAuth();

  const canEvaluate = useMemo(() => {
    if (!meeting.enable_evaluation) return false;
    const isCreator = Number(meeting.created_by ?? NaN) === Number(user?.id);
    const isTrainerInList = (meeting.trainers ?? []).some(
      (t) => Number(t.id) === Number(user?.id)
    );
    const canManage = hasPermission('meeting:manage');
    return isCreator || isTrainerInList || canManage;
  }, [meeting, user?.id, hasPermission]);

  const { data: existing } = useMeetingOverallEvaluation(meeting.id, canEvaluate);

  if (!canEvaluate) return null;

  const evaluated = Boolean(existing);

  return (
    <Tooltip title={evaluated ? 'Đã đánh giá — chạm để cập nhật' : 'Đánh giá buổi học'}>
      <button
        type="button"
        aria-label="Đánh giá buổi học"
        className={`absolute top-1 right-1 z-10 flex items-center justify-center rounded-full bg-white/85 hover:bg-white shadow-sm transition-colors ${compact ? 'w-6 h-6' : 'w-7 h-7'}`}
        onClick={(e) => {
          e.stopPropagation();
          onEvaluate(meeting);
        }}
        onKeyDown={(e) => {
          // Chặn phím Enter/Space lan lên block (tránh điều hướng sang chi tiết);
          // kích hoạt thật vẫn do onClick (click tổng hợp từ nút native) xử lý.
          if (e.key === 'Enter' || e.key === ' ') {
            e.stopPropagation();
          }
        }}
      >
        {evaluated ? (
          <StarFilled style={{ color: '#f59e0b', fontSize: compact ? 12 : 14 }} />
        ) : (
          <StarOutlined style={{ color: '#f59e0b', fontSize: compact ? 12 : 14 }} />
        )}
      </button>
    </Tooltip>
  );
};
