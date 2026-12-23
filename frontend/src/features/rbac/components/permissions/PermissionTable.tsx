import React from 'react';
import { Table, Space, Tag, Avatar, Typography, Button, Popconfirm, type TablePaginationConfig } from 'antd';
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

interface PermissionTableProps {
    permissions: PermissionRequestResponse[];
    isLoading: boolean;
    userNameById?: Record<number, string>;
    canApprove: boolean;
    canReject: boolean;
    canCancel: boolean;
    pagination?: TablePaginationConfig | false;
    onViewDetail: (item: PermissionRequestResponse) => void;
    onApprove: (item: PermissionRequestResponse) => void;
    onReject: (item: PermissionRequestResponse) => void;
    onCancel: (item: PermissionRequestResponse) => void;
}

export const PermissionTable: React.FC<PermissionTableProps> = ({
    permissions,
    isLoading,
    userNameById = {},
    canApprove,
    canReject,
    canCancel,
    pagination,
    onViewDetail,
    onApprove,
    onReject,
    onCancel,
}) => {
    const columns = [
        {
            title: 'Người gửi',
            key: 'user',
            render: (_: unknown, record: PermissionRequestResponse) => (
                <Space>
                    <Avatar
                        src={record.user?.avatar_url || undefined}
                        icon={<UserOutlined />}
                        className="bg-linear-to-br from-indigo-500 to-purple-500 shadow-sm"
                        size="small"
                    />
                    <div>
                        <Text strong className="block">
                            {record.user?.name || userNameById[record.user_id] || `User #${record.user_id}`}
                        </Text>
                        {record.user?.email && (
                            <Text type="secondary" className="text-xs">
                                {record.user.email}
                            </Text>
                        )}
                    </div>
                </Space>
            ),
        },
        {
            title: 'Loại phép',
            dataIndex: 'category',
            key: 'category',
            render: (category: string) => (
                <Tag color={CATEGORY_COLORS[category.toLowerCase()] || 'default'} className="font-medium px-3 rounded-full">
                    {CATEGORY_LABELS[category.toLowerCase()] || category}
                </Tag>
            ),
        },
        {
            title: 'Trạng thái',
            dataIndex: 'status',
            key: 'status',
            width: 120,
            render: (status: string) => (
                <Tag color={STATUS_COLORS[status.toLowerCase()] || 'default'} className="font-medium px-2 rounded-full">
                    {STATUS_LABELS[status.toLowerCase()] || status}
                </Tag>
            ),
        },
        {
            title: 'Lý do',
            dataIndex: 'note',
            key: 'note',
            render: (note: string) => (
                <div className="text-gray-700 whitespace-pre-wrap break-words leading-relaxed">
                    {note || '—'}
                </div>
            ),
        },
        {
            title: 'Ngày tạo',
            dataIndex: 'created_at',
            key: 'created_at',
            width: 150,
            render: (createdAt: string) => (
                <Text type="secondary" className="whitespace-nowrap">
                    {dayjs(createdAt).isValid() ? dayjs(createdAt).format('DD/MM/YYYY HH:mm') : '—'}
                </Text>
            ),
        },
        {
            title: 'Thao tác',
            key: 'actions',
            width: 170,
            render: (_: unknown, record: PermissionRequestResponse) => {
                const canDecide = record.status === 'SUBMITTED';
                const canCancelItem = record.status === 'SUBMITTED' || record.status === 'APPROVED';
                return (
                    <Space onClick={(e) => e.stopPropagation()}>
                        {canDecide && (
                            <Button
                                icon={<CheckOutlined />}
                                size="small"
                                type="primary"
                                onClick={() => onApprove(record)}
                                disabled={!canApprove}
                            />
                        )}
                        {canDecide && (
                            <Button
                                icon={<CloseOutlined />}
                                size="small"
                                danger
                                onClick={() => onReject(record)}
                                disabled={!canReject}
                            />
                        )}
                        {canCancelItem && (
                            <Popconfirm
                                title="Hủy đơn này?"
                                onConfirm={() => onCancel(record)}
                                disabled={!canCancel}
                                okText="Hủy đơn"
                                cancelText="Không"
                            >
                                <Button icon={<StopOutlined />} size="small" disabled={!canCancel} />
                            </Popconfirm>
                        )}
                    </Space>
                );
            },
        },
    ];

    return (
        <Table
            columns={columns}
            dataSource={permissions}
            rowKey="id"
            loading={isLoading}
            className="border border-gray-100 rounded-lg custom-table cursor-pointer"
            pagination={pagination !== undefined ? pagination : {
                defaultPageSize: 20,
                pageSizeOptions: ['10', '20', '50', '100'],
                showSizeChanger: true,
                showTotal: (total, range) => `${range[0]}-${range[1]} của ${total} đơn phép`,
            }}
            onRow={(record) => ({
                onClick: () => onViewDetail(record),
                style: { cursor: 'pointer' },
            })}
        />
    );
};
