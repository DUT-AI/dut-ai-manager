import React from 'react';
import { Drawer, Descriptions, Tag, Space, Typography, Button, Card, Divider, Grid, Spin } from 'antd';
import {
    UserOutlined,
    CheckOutlined,
    CloseOutlined,
    StopOutlined,
    FileTextOutlined,
    ClockCircleOutlined,
    SwapOutlined,
    InfoCircleOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type {
    PermissionRequestResponse,
    PermissionRequestDetailResponse,
} from '@/features/activity/types/activity.types';
import { usePermissionRequestDetail } from '@/features/rbac/hooks/usePermissionRequests';
import { CATEGORY_COLORS, CATEGORY_LABELS, STATUS_COLORS, STATUS_LABELS } from './constants';

const { Title, Text } = Typography;

interface PermissionDetailDrawerProps {
    isOpen: boolean;
    item: PermissionRequestResponse | PermissionRequestDetailResponse | null;
    canApprove: boolean;
    canReject: boolean;
    canCancel: boolean;
    onClose: () => void;
    onApprove: (item: PermissionRequestResponse) => void;
    onReject: (item: PermissionRequestResponse) => void;
    onCancel: (item: PermissionRequestResponse) => void;
}

export const PermissionDetailDrawer: React.FC<PermissionDetailDrawerProps> = ({
    isOpen,
    item: initialItem,
    canApprove,
    canReject,
    canCancel,
    onClose,
    onApprove,
    onReject,
    onCancel,
}) => {
    const screens = Grid.useBreakpoint();
    const { data: detailData, isLoading } = usePermissionRequestDetail(initialItem?.id, isOpen);
    const item = (detailData || initialItem) as PermissionRequestDetailResponse | null;

    if (!item) return null;

    const statusKey = item.status.toLowerCase();
    const canDecide = item.status === 'SUBMITTED';
    const canCancelItem = item.status === 'SUBMITTED' || item.status === 'APPROVED';

    return (
        <Drawer
            title={
                <Space>
                    <InfoCircleOutlined className="text-indigo-500" />
                    <span>Chi tiết Đơn xin phép</span>
                </Space>
            }
            placement="right"
            onClose={onClose}
            open={isOpen}
            width={screens.md ? 500 : '100%'}
        >
            <Spin spinning={isLoading}>
                <div className="flex flex-col h-full">
                    <div className="flex-1 overflow-y-auto px-1">
                        <Descriptions column={1} bordered size="small" className="mb-6 bg-white rounded-lg shadow-xs overflow-hidden">
                            <Descriptions.Item label="Người gửi">
                                <Space>
                                    <UserOutlined />
                                    <Text strong>{`#${item.user_id}`}</Text>
                                </Space>
                            </Descriptions.Item>
                            <Descriptions.Item label="Loại phép">
                                <Tag color={CATEGORY_COLORS[item.category.toLowerCase()] || 'default'} className="rounded-full px-3">
                                    {CATEGORY_LABELS[item.category.toLowerCase()] || item.category}
                                </Tag>
                            </Descriptions.Item>
                            <Descriptions.Item label="Trạng thái">
                                <Tag color={STATUS_COLORS[statusKey] || 'default'} className="rounded-full px-3">
                                    {STATUS_LABELS[statusKey] || item.status}
                                </Tag>
                            </Descriptions.Item>
                            {item.start_time && (
                                <Descriptions.Item label="Thời gian">
                                    {dayjs(item.start_time).format('DD/MM/YYYY HH:mm')}
                                </Descriptions.Item>
                            )}
                        </Descriptions>

                        {item.category === 'JOIN_MEETING' ? (
                            <>
                                <Divider style={{ textAlign: 'left' }} className="mb-4!">Tham gia buổi sinh hoạt</Divider>
                                <div className="mb-6">
                                    <Card size="small" className="bg-cyan-50/40 border-cyan-200 rounded-lg">
                                        <Text type="secondary" className="text-xs block mb-1">Buổi sinh hoạt muốn tham gia:</Text>
                                        <Text strong className="text-cyan-700">#{item.meeting_id ?? 'N/A'}</Text>
                                    </Card>
                                </div>
                            </>
                        ) : item.category === 'CHANGE_MEETING' ? (
                            <>
                                <Divider style={{ textAlign: 'left' }} className="mb-4!">Chuyển ca sinh hoạt</Divider>
                                <div className="mb-6 space-y-3">
                                    <Card size="small" className="bg-gray-50/50 border-gray-200 rounded-lg">
                                        <Text type="secondary" className="text-xs block mb-1">Ca hiện tại:</Text>
                                        <Text strong className="text-gray-700">#{item.old_meeting_id ?? 'Chưa có ca'}</Text>
                                    </Card>
                                    <div className="flex justify-center text-purple-600">
                                        <SwapOutlined className="text-lg rotate-90 my-1" />
                                    </div>
                                    <Card size="small" className="bg-purple-50/40 border-purple-200 rounded-lg">
                                        <Text type="secondary" className="text-xs block mb-1">Ca chuyển đến:</Text>
                                        <Text strong className="text-purple-700">#{item.meeting_id ?? 'N/A'}</Text>
                                    </Card>
                                </div>
                            </>
                        ) : (item.homework_id || item.meeting_id) && (
                            <>
                                <Divider style={{ textAlign: 'left' }} className="mb-4!">Liên quan</Divider>
                                <div className="mb-6 space-y-2">
                                    {item.homework_id && (
                                        <Card size="small" className="bg-indigo-50/30 border-indigo-100 rounded-lg">
                                            <Title level={5} className="mb-1! text-indigo-700">
                                                <Space><FileTextOutlined /> Bài tập #{item.homework_id}</Space>
                                            </Title>
                                        </Card>
                                    )}
                                    {item.meeting_id && (
                                        <Card size="small" className="bg-purple-50/30 border-purple-100 rounded-lg">
                                            <Title level={5} className="mb-1! text-purple-700">
                                                <Space><ClockCircleOutlined /> Buổi sinh hoạt #{item.meeting_id}</Space>
                                            </Title>
                                        </Card>
                                    )}
                                </div>
                            </>
                        )}

                        <Divider style={{ textAlign: 'left' }} className="mb-4!">Nội dung / Lý do</Divider>
                        <div className="bg-gray-50 p-4 rounded-lg border border-gray-100 text-gray-700 whitespace-pre-wrap">
                            {item.note}
                        </div>

                        <Divider style={{ textAlign: 'left' }}>Thông tin hệ thống</Divider>
                        <Descriptions column={1} size="small" className="text-gray-500">
                            <Descriptions.Item label="Ngày tạo">
                                {dayjs(item.created_at).format('DD/MM/YYYY HH:mm:ss')}
                            </Descriptions.Item>
                            {item.updated_at !== item.created_at && (
                                <Descriptions.Item label="Cập nhật lần cuối">
                                    {dayjs(item.updated_at).format('DD/MM/YYYY HH:mm:ss')}
                                </Descriptions.Item>
                            )}
                            {item.decided_by && (
                                <Descriptions.Item label="Người quyết định">
                                    #{item.decided_by}
                                    {item.decided_at ? ` · ${dayjs(item.decided_at).format('DD/MM/YYYY HH:mm')}` : ''}
                                </Descriptions.Item>
                            )}
                            {item.decision_note && (
                                <Descriptions.Item label="Ghi chú quyết định">
                                    {item.decision_note}
                                </Descriptions.Item>
                            )}
                            {item.cancelled_by && (
                                <Descriptions.Item label="Người hủy">
                                    #{item.cancelled_by}
                                    {item.cancelled_at ? ` · ${dayjs(item.cancelled_at).format('DD/MM/YYYY HH:mm')}` : ''}
                                </Descriptions.Item>
                            )}
                            {item.cancel_reason && (
                                <Descriptions.Item label="Lý do hủy">
                                    {item.cancel_reason}
                                </Descriptions.Item>
                            )}
                        </Descriptions>
                    </div>

                    <div className="pt-4 border-t border-gray-100 flex justify-end gap-2">
                        {canDecide && canApprove && (
                            <Button
                                type="primary"
                                icon={<CheckOutlined />}
                                onClick={() => onApprove(item)}
                            >
                                Duyệt
                            </Button>
                        )}
                        {canDecide && canReject && (
                            <Button
                                danger
                                icon={<CloseOutlined />}
                                onClick={() => onReject(item)}
                            >
                                Từ chối
                            </Button>
                        )}
                        {canCancelItem && canCancel && (
                            <Button
                                icon={<StopOutlined />}
                                onClick={() => onCancel(item)}
                            >
                                Hủy đơn
                            </Button>
                        )}
                    </div>
                </div>
            </Spin>
        </Drawer>
    );
};
