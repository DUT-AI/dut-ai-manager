import React from 'react';
import { List, Card, Tag, Avatar, Typography, Button, Popconfirm } from 'antd';
import {
    UserOutlined,
    EditOutlined,
    DeleteOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type { PermissionRequestResponse } from '@/features/activity/types/activity.types';
import { CATEGORY_COLORS, CATEGORY_LABELS } from './constants';

const { Text } = Typography;

interface PermissionMobileListProps {
    permissions: PermissionRequestResponse[];
    isLoading: boolean;
    canUpdate: boolean;
    canDelete: boolean;
    onViewDetail: (item: PermissionRequestResponse) => void;
    onEdit: (item: PermissionRequestResponse) => void;
    onDelete: (id: number) => void;
}

export const PermissionMobileList: React.FC<PermissionMobileListProps> = ({
    permissions,
    isLoading,
    canUpdate,
    canDelete,
    onViewDetail,
    onEdit,
    onDelete,
}) => {
    return (
        <div className="mt-4 px-3">
            <List
                dataSource={permissions}
                loading={isLoading}
                split={false}
                renderItem={(record) => (
                    <List.Item className="px-2 mb-4! border-0!">
                        <Card
                            className="w-full shadow-sm border-gray-100 overflow-hidden"
                            styles={{ body: { padding: '16px' } }}
                            onClick={() => onViewDetail(record)}
                        >
                            <div className="flex items-center justify-between gap-2 mb-4">
                                <Tag color={CATEGORY_COLORS[record.category.toLowerCase()] || 'default'} className="m-0 font-medium px-3 rounded-full">
                                    {CATEGORY_LABELS[record.category.toLowerCase()] || record.category}
                                </Tag>
                                <Text type="secondary" className="text-xs whitespace-nowrap">
                                    {dayjs(record.created_at).isValid() ? dayjs(record.created_at).format('DD/MM/YYYY HH:mm') : '—'}
                                </Text>
                            </div>

                            <div className="flex items-center gap-3 mb-3">
                                <Avatar
                                    src={record.creator?.avatar_url}
                                    icon={<UserOutlined />}
                                    className="bg-linear-to-br from-indigo-500 to-purple-500 shadow-sm shrink-0"
                                    size="large"
                                />
                                <div className="flex flex-col min-w-0 flex-1">
                                    <Text strong className="truncate text-base">
                                        {record.creator?.name || (record.creator?.id ? `#${record.creator.id}` : 'N/A')}
                                    </Text>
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
                                <Button
                                    icon={<EditOutlined />}
                                    size="small"
                                    onClick={() => onEdit(record)}
                                    disabled={!canUpdate}
                                >
                                    Sửa
                                </Button>
                                <Popconfirm
                                    title="Xóa đơn này?"
                                    onConfirm={() => onDelete(record.id)}
                                    disabled={!canDelete}
                                    okText="Xóa"
                                    cancelText="Hủy"
                                >
                                    <Button icon={<DeleteOutlined />} size="small" danger disabled={!canDelete}>
                                        Xóa
                                    </Button>
                                </Popconfirm>
                            </div>
                        </Card>
                    </List.Item>
                )}
            />
        </div>
    );
};
