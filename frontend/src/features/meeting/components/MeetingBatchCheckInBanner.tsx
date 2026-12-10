import React from 'react';
import { Typography, Button, Popconfirm, message } from 'antd';
import { ThunderboltOutlined } from '@ant-design/icons';
import { AttendanceStatus, PunctualityStatus } from '../types/meeting.types';
import { useBatchCheckInParticipants, useMeetingDetail } from '../hooks/useMeetings';
import { useMeetingPermissions } from '../hooks/useMeetingPermissions';

const { Text } = Typography;

interface Props {
  meetingId: number;
}

export const MeetingBatchCheckInBanner: React.FC<Props> = ({ meetingId }) => {
  const { data: meeting, refetch } = useMeetingDetail(meetingId);
  const batchCheckInMutation = useBatchCheckInParticipants();
  const { isTrainer } = useMeetingPermissions(meeting);

  if (!meeting) return null;

  const allParticipants = [...(meeting.trainers || []), ...(meeting.trainees || [])];
  const unjoinedParticipants = allParticipants.filter(
    (p) =>
      p.attendance_status === AttendanceStatus.NOT_CHECKED_IN &&
      p.punctuality_status !== PunctualityStatus.ABSENT_EXCUSED
  );
  const unjoinedCount = unjoinedParticipants.length;

  if (!isTrainer || unjoinedCount === 0) {
    return null;
  }

  const handleQuickCheckInAll = async () => {
    try {
      await batchCheckInMutation.mutateAsync({
        meetingId: meeting.id,
        payload: {
          user_ids: unjoinedParticipants.map((p) => p.user_id),
        },
      });
      message.success(`Đã điểm danh thành công cho ${unjoinedCount} học viên`);
      refetch();
    } catch {
      message.error('Có lỗi xảy ra khi điểm danh tất cả');
    }
  };

  return (
    <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 bg-gradient-to-r from-emerald-50 to-teal-50 border border-emerald-200 rounded-xl p-3.5 shadow-sm">
      <div className="flex items-center gap-2.5">
        <div className="w-8 h-8 rounded-lg bg-emerald-100 flex items-center justify-center text-emerald-600 font-bold">
          <ThunderboltOutlined />
        </div>
        <div>
          <Text strong className="text-emerald-950 text-sm block">
            Điểm danh nhanh hàng loạt
          </Text>
          <Text type="secondary" className="text-xs text-emerald-800">
            Hiện có <strong>{unjoinedCount}</strong> học viên chưa check-in buổi học này.
          </Text>
        </div>
      </div>
      <Popconfirm
        title="Điểm danh nhanh tất cả?"
        description={`Bạn có chắc muốn điểm danh nhanh cho tất cả ${unjoinedCount} học viên chưa check-in?`}
        onConfirm={handleQuickCheckInAll}
        okText="Điểm danh tất cả"
        cancelText="Hủy"
        disabled={batchCheckInMutation.isPending}
      >
        <Button
          type="primary"
          icon={<ThunderboltOutlined />}
          className="bg-emerald-600 hover:!bg-emerald-500 shadow-sm font-medium"
          loading={batchCheckInMutation.isPending}
        >
          Điểm danh tất cả ({unjoinedCount})
        </Button>
      </Popconfirm>
    </div>
  );
};
