import React from 'react';
import { Space, Tag, Tooltip } from 'antd';
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  CloseCircleOutlined,
  EditOutlined,
  MinusCircleOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { AttendanceStatus, PunctualityStatus } from '../types/meeting.types';

export interface ParticipantStatusTagProps {
  attendanceStatus: AttendanceStatus;
  punctualityStatus: PunctualityStatus;
  isManualOverride?: boolean;
  pendingPermissionCategory?: string | null;
  expectedArrivalTime?: string | null;
  className?: string;
}

const ATTENDANCE_CONFIG: Record<
  AttendanceStatus,
  { color: string; icon: React.ReactNode; label: string }
> = {
  [AttendanceStatus.NOT_CHECKED_IN]: {
    color: 'default',
    icon: <MinusCircleOutlined />,
    label: 'Chưa check-in',
  },
  [AttendanceStatus.CHECKED_IN]: {
    color: 'green',
    icon: <CheckCircleOutlined />,
    label: 'Đang tham gia',
  },
  [AttendanceStatus.CHECKED_OUT]: {
    color: 'cyan',
    icon: <CheckCircleOutlined />,
    label: 'Đã hoàn thành',
  },
  [AttendanceStatus.ABSENT]: {
    color: 'red',
    icon: <CloseCircleOutlined />,
    label: 'Vắng mặt',
  },
};

const PUNCTUALITY_CONFIG: Record<
  Exclude<PunctualityStatus, 'PENDING'>,
  { color: string; icon: React.ReactNode; label: string }
> = {
  [PunctualityStatus.ON_TIME]: {
    color: 'green',
    icon: <CheckCircleOutlined />,
    label: 'Đúng giờ',
  },
  [PunctualityStatus.LATE_EXCUSED]: {
    color: 'blue',
    icon: <ClockCircleOutlined />,
    label: 'Trễ (Có phép)',
  },
  [PunctualityStatus.LATE_UNEXCUSED]: {
    color: 'orange',
    icon: <ClockCircleOutlined />,
    label: 'Trễ (Không phép)',
  },
  [PunctualityStatus.ABSENT_EXCUSED]: {
    color: 'purple',
    icon: <CloseCircleOutlined />,
    label: 'Vắng (Có phép)',
  },
  [PunctualityStatus.ABSENT_UNEXCUSED]: {
    color: 'red',
    icon: <CloseCircleOutlined />,
    label: 'Vắng (Không phép)',
  },
};

export const ParticipantStatusTag: React.FC<ParticipantStatusTagProps> = ({
  attendanceStatus,
  punctualityStatus,
  isManualOverride = false,
  pendingPermissionCategory = null,
  expectedArrivalTime = null,
  className = 'm-0 px-2.5 py-0.5 text-xs font-medium',
}) => {
  const attendanceCfg =
    ATTENDANCE_CONFIG[attendanceStatus] ?? ATTENDANCE_CONFIG[AttendanceStatus.NOT_CHECKED_IN];

  const punctualityCfg =
    punctualityStatus !== PunctualityStatus.PENDING
      ? PUNCTUALITY_CONFIG[punctualityStatus]
      : null;

  const showPendingLate =
    attendanceStatus === AttendanceStatus.NOT_CHECKED_IN &&
    (pendingPermissionCategory === 'LATE' || Boolean(expectedArrivalTime));

  const formattedExpectedArrival =
    expectedArrivalTime && dayjs(expectedArrivalTime).isValid()
      ? dayjs(expectedArrivalTime).format('HH:mm')
      : null;

  return (
    <Space size={[4, 4]} wrap>
      <Tag color={attendanceCfg.color} icon={attendanceCfg.icon} className={className}>
        {attendanceCfg.label}
      </Tag>

      {punctualityCfg && (
        <Tag color={punctualityCfg.color} icon={punctualityCfg.icon} className={className}>
          {punctualityCfg.label}
        </Tag>
      )}

      {showPendingLate && (
        <Tooltip
          title={
            formattedExpectedArrival
              ? `Có đơn xin đi trễ, dự kiến đến lúc ${formattedExpectedArrival}`
              : 'Có đơn xin đi trễ đang hiệu lực'
          }
        >
          <Tag color="blue" icon={<ClockCircleOutlined />} className={className}>
            {formattedExpectedArrival
              ? `Xin đi trễ (${formattedExpectedArrival})`
              : 'Xin đi trễ'}
          </Tag>
        </Tooltip>
      )}

      {isManualOverride && (
        <Tooltip title="Trạng thái được chỉnh tay bởi Admin/Trainer">
          <Tag color="gold" icon={<EditOutlined />} className={className}>
            Đã chỉnh tay
          </Tag>
        </Tooltip>
      )}
    </Space>
  );
};
