import React from 'react';
import { List, Card, Tag, Avatar, Typography, Button, Popconfirm } from 'antd';
import {
    UserOutlined,
    CheckOutlined,
    CloseOutlined,
    StopOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type { PermissionRequestResponse } from '@/features/activity/types/activity.types';
import { CATEGORY_COLORS, CATEGORY_LABELS, STATUS_COLORS, STATUS_LABELS } from './constants';

const { Text } = Typography;

interface PermissionMobileListProps {
    permissions: PermissionRequestResponse[];
    isLoading: boolean;
    userNameById?: Record<number, string>;
    canApprove: boolean;
    canReject: boolean;
    canCancel: boolean;
    onViewDetail: (item: PermissionRequestResponse) => void;
    onApprove: (item: PermissionRequestResponse) => void;
    onReject: (item: PermissionRequestResponse) => void;
    onCancel: (item: PermissionRequestResponse) => void;
}

export const PermissionMobileList: React.FC<PermissionMobileListProps> = ({
    permissions,
    isLoading,
    userNameById = {},
    canApprove,
    canReject,
    canCancel,
    onViewDetail,
    onApprove,
    onReject,
    onCancel,
}) => {
    return (
        <div className="mt-4 px-3">
            <List
                dataSource={permissions}
                loading={isLoading}
                split={false}
                renderItem={(record) => {
                    const canDecide = record.status === 'SUBMITTED';
                    const canCancelItem = record.status === 'SUBMITTED' || record.status === 'APPROVED';
                    return (
                        <List.Item className="px-2 mb-4! border-0!">
                            <Card
                                className="w-full shadow-sm border-gray-100 overflow-hidden"
                                styles={{ body: { padding: '16px' } }}
                                onClick={() => onViewDetail(record)}
                            >
                                <div className="flex items-center justify-between gap-2 mb-4">
                                    <div className="flex items-center gap-2 flex-wrap">
                                        <Tag color={CATEGORY_COLORS[record.category.toLowerCase()] || 'default'} className="m-0 font-medium px-3 rounded-full">
                                            {CATEGORY_LABELS[record.category.toLowerCase()] || record.category}
                                        </Tag>
                                        <Tag color={STATUS_COLORS[record.status.toLowerCase()] || 'default'} className="m-0 font-medium px-2 rounded-full">
                                            {STATUS_LABELS[record.status.toLowerCase()] || record.status}
                                        </Tag>
                                    </div>
                                    <Text type="secondary" className="text-xs whitespace-nowrap">
                                        {dayjs(record.created_at).isValid() ? dayjs(record.created_at).format('DD/MM/YYYY HH:mm') : '—'}
                                    </Text>
                                </div>

                                <div className="flex items-center gap-3 mb-3">
                                    <Avatar
                                        src={record.user?.avatar_url || undefined}
                                        icon={<UserOutlined />}
                                        className="bg-linear-to-br from-indigo-500 to-purple-500 shadow-sm shrink-0"
                                        size="large"
                                    />
                                    <div className="flex flex-col min-w-0 flex-1">
                                        <Text strong className="truncate text-base">
                                            {record.user?.name || userNameById[record.user_id] || `User #${record.user_id}`}
                                        </Text>
                                        {record.user?.email && (
                                            <Text type="secondary" className="truncate text-xs">
                                                {record.user.email}
                                            </Text>
                                        )}
                                    </div>
                                </div>

                                {record.note && (
                                    <div className="mb-4 bg-gray-50 px-3 py-2 rounded-lg border border-gray-100 text-sm text-gray-700 whitespace-pre-wrap break-words leading-relaxed">
                                        {record.note}
                                    </div>
                                )}

                                <div
                                    role="presentation"
                                    className="flex justify-end items-center pt-3 border-t border-gray-50 bg-gray-50 -mx-4 -mb-4 px-4 py-3 gap-2"
                                    onClick={(e) => e.stopPropagation()}
                                    onKeyDown={(e) => e.stopPropagation()}
                                >
                                    {canDecide && (
                                        <Button
                                            icon={<CheckOutlined />}
                                            size="small"
                                            type="primary"
                                            onClick={() => onApprove(record)}
                                            disabled={!canApprove}
                                        >
                                            Duyệt
                                        </Button>
                                    )}
                                    {canDecide && (
                                        <Button
                                            icon={<CloseOutlined />}
                                            size="small"
                                            danger
                                            onClick={() => onReject(record)}
                                            disabled={!canReject}
                                        >
                                            Từ chối
                                        </Button>
                                    )}
                                    {canCancelItem && (
                                        <Popconfirm
                                            title="Hủy đơn này?"
                                            onConfirm={() => onCancel(record)}
                                            disabled={!canCancel}
                                            okText="Hủy đơn"
                                            cancelText="Không"
                                        >
                                            <Button icon={<StopOutlined />} size="small" disabled={!canCancel}>
                                                Hủy
                                            </Button>
                                        </Popconfirm>
                                    )}
                                </div>
                            </Card>
                        </List.Item>
                    );
                }}
            />
        </div>
    );
};
