import React from 'react';
import { Tag } from 'antd';
import {
  CameraOutlined,
  IdcardOutlined,
  UserOutlined,
} from '@ant-design/icons';
import { CheckInMethod } from '../types/meeting.types';

interface CheckInMethodBadgeProps {
  method?: CheckInMethod | null;
  className?: string;
}

const METHOD_CONFIG: Record<
  CheckInMethod,
  { label: string; color: string; icon: React.ReactNode }
> = {
  [CheckInMethod.ADMIN]: {
    label: 'Admin',
    color: 'purple',
    icon: <UserOutlined />,
  },
  [CheckInMethod.CARD]: {
    label: 'Thẻ',
    color: 'geekblue',
    icon: <IdcardOutlined />,
  },
  [CheckInMethod.FACE]: {
    label: 'Khuôn mặt',
    color: 'cyan',
    icon: <CameraOutlined />,
  },
};

export const CheckInMethodBadge: React.FC<CheckInMethodBadgeProps> = ({
  method,
  className = 'm-0 px-2 py-0.5 text-xs font-medium',
}) => {
  if (!method) {
    return null;
  }

  const config = METHOD_CONFIG[method];
  if (!config) {
    return null;
  }

  return (
    <Tag color={config.color} icon={config.icon} className={className}>
      {config.label}
    </Tag>
  );
};
