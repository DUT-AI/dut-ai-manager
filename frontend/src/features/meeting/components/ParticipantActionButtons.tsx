import React, { useState } from 'react';
import { Space, Button, Popconfirm, Tooltip, message } from 'antd';
import {
  CheckOutlined,
  EditOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type { ParticipantResponse } from '../types/meeting.types';
import { AttendanceStatus, PunctualityStatus } from '../types/meeting.types';
import { useUpdateParticipantStatus, useMeetingDetail } from '../hooks/useMeetings';

interface Props {
  meetingId: number;
  record: ParticipantResponse;
  isTrainer: boolean;
  onEditStatus: (participant: ParticipantResponse) => void;
}

export const ParticipantActionButtons: React.FC<Props> = ({
  meetingId,
  record,
  isTrainer,
  onEditStatus,
}) => {
  const [loading, setLoading] = useState(false);
  const updateParticipantStatusMutation = useUpdateParticipantStatus();
  const { refetch } = useMeetingDetail(meetingId);

  const isJoined =
    record.attendance_status === AttendanceStatus.CHECKED_IN ||
    record.attendance_status === AttendanceStatus.CHECKED_OUT;

  const handleQuickCheckIn = async (isCheckIn: boolean) => {
    try {
      setLoading(true);
      if (isCheckIn) {
        await updateParticipantStatusMutation.mutateAsync({
          meetingId,
          userId: record.user_id,
          payload: {
            attendance_status: AttendanceStatus.CHECKED_IN,
            punctuality_status: PunctualityStatus.ON_TIME,
            check_in_at: dayjs().toISOString(),
          },
        });
        message.success(`Đã điểm danh cho ${record.user_name || 'học viên'}`);
      } else {
        await updateParticipantStatusMutation.mutateAsync({
          meetingId,
          userId: record.user_id,
          payload: {
            attendance_status: AttendanceStatus.NOT_CHECKED_IN,
            punctuality_status: PunctualityStatus.PENDING,
            check_in_at: null,
            check_out_at: null,
          },
        });
        message.success(`Đã hủy điểm danh cho ${record.user_name || 'học viên'}`);
      }
      refetch();
    } catch {
      message.error(isCheckIn ? 'Điểm danh thất bại' : 'Hủy điểm danh thất bại');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Space size="small">
      {isTrainer && (
        <>
          {!isJoined ? (
            <Button
              type="primary"
              size="small"
              icon={<ThunderboltOutlined />}
              className="bg-emerald-600 hover:!bg-emerald-500 text-white font-medium"
              loading={loading}
              onClick={() => handleQuickCheckIn(true)}
            >
              Check-in
            </Button>
          ) : (
            <Popconfirm
              title="Hủy điểm danh?"
              description={`Bạn có chắc muốn hủy điểm danh của ${record.user_name || 'học viên này'}?`}
              onConfirm={() => handleQuickCheckIn(false)}
              okText="Hủy điểm danh"
              cancelText="Đóng"
            >
              <Button
                size="small"
                icon={<CheckOutlined />}
                className="text-emerald-700 bg-emerald-50 border-emerald-300 hover:!bg-emerald-100 font-medium"
                loading={loading}
              >
                Đã Check-in
              </Button>
            </Popconfirm>
          )}
        </>
      )}

      {isTrainer && (
        <Tooltip title="Chỉnh sửa chi tiết trạng thái">
          <Button
            icon={<EditOutlined />}
            size="small"
            onClick={() => onEditStatus(record)}
          />
        </Tooltip>
      )}
    </Space>
  );
};
