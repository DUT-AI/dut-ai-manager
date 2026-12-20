import React from 'react';
import { Avatar, Drawer, Descriptions, Tag, Space, Typography, Button, Card, Divider, Grid, Spin } from 'antd';
import {
    UserOutlined,
    CheckOutlined,
    CloseOutlined,
    StopOutlined,
    FileTextOutlined,
    ClockCircleOutlined,
    SwapOutlined,
    InfoCircleOutlined,
    CalendarOutlined,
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

const formatMeetingRange = (startTime?: string | null, endTime?: string | null) => {
    if (!startTime) return null;
    const start = dayjs(startTime);
    if (!endTime) return start.format('DD/MM/YYYY HH:mm');
    const end = dayjs(endTime);
    if (start.isSame(end, 'day')) {
        return `${start.format('DD/MM/YYYY HH:mm')} - ${end.format('HH:mm')}`;
    }
    return `${start.format('DD/MM/YYYY HH:mm')} - ${end.format('DD/MM/YYYY HH:mm')}`;
};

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
    const senderName = item.user?.name || `Thành viên #${item.user_id}`;
    const decidedByName = item.decided_by_user?.name || (item.decided_by ? `Thành viên #${item.decided_by}` : null);
    const cancelledByName = item.cancelled_by_user?.name || (item.cancelled_by ? `Thành viên #${item.cancelled_by}` : null);
    const timeLabel = item.category === 'POSTPONE' ? 'Hạn xin gia hạn' : item.category === 'LATE' ? 'Giờ dự kiến đến' : 'Thời gian';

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
                                <Space align="center">
                                    <Avatar
                                        size="small"
                                        src={item.user?.avatar_url ?? undefined}
                                        icon={<UserOutlined />}
                                    />
                                    <div className="flex flex-col leading-tight">
                                        <Text strong>{senderName}</Text>
                                        {item.user?.email && (
                                            <Text type="secondary" className="text-xs">
                                                {item.user.email}
                                            </Text>
                                        )}
                                    </div>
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
                                <Descriptions.Item label={timeLabel}>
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
                                        <Text strong className="text-cyan-700 block">
                                            {item.meeting?.title || (item.meeting_id ? `Buổi sinh hoạt #${item.meeting_id}` : 'N/A')}
                                        </Text>
                                        {item.meeting && (
                                            <Space className="text-xs text-gray-500 mt-1">
                                                <CalendarOutlined />
                                                <span>{formatMeetingRange(item.meeting.start_time, item.meeting.end_time)}</span>
                                            </Space>
                                        )}
                                    </Card>
                                </div>
                            </>
                        ) : item.category === 'CHANGE_MEETING' ? (
                            <>
                                <Divider style={{ textAlign: 'left' }} className="mb-4!">Chuyển ca sinh hoạt</Divider>
                                <div className="mb-6 space-y-3">
                                    <Card size="small" className="bg-gray-50/50 border-gray-200 rounded-lg">
                                        <Text type="secondary" className="text-xs block mb-1">Ca hiện tại:</Text>
                                        <Text strong className="text-gray-700 block">
                                            {item.old_meeting?.title || (item.old_meeting_id ? `Buổi sinh hoạt #${item.old_meeting_id}` : 'Chưa có ca')}
                                        </Text>
                                        {item.old_meeting && (
                                            <Space className="text-xs text-gray-500 mt-1">
                                                <CalendarOutlined />
                                                <span>{formatMeetingRange(item.old_meeting.start_time, item.old_meeting.end_time)}</span>
                                            </Space>
                                        )}
                                    </Card>
                                    <div className="flex justify-center text-purple-600">
                                        <SwapOutlined className="text-lg rotate-90 my-1" />
                                    </div>
                                    <Card size="small" className="bg-purple-50/40 border-purple-200 rounded-lg">
                                        <Text type="secondary" className="text-xs block mb-1">Ca chuyển đến:</Text>
                                        <Text strong className="text-purple-700 block">
                                            {item.meeting?.title || (item.meeting_id ? `Buổi sinh hoạt #${item.meeting_id}` : 'N/A')}
                                        </Text>
                                        {item.meeting && (
                                            <Space className="text-xs text-gray-500 mt-1">
                                                <CalendarOutlined />
                                                <span>{formatMeetingRange(item.meeting.start_time, item.meeting.end_time)}</span>
                                            </Space>
                                        )}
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
                                                <Space>
                                                    <FileTextOutlined />
                                                    <span>{item.homework?.title || `Bài tập #${item.homework_id}`}</span>
                                                </Space>
                                            </Title>
                                            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-gray-500">
                                                <span>Mã bài tập: #{item.homework_id}</span>
                                                {item.homework?.assignee_deadline && (
                                                    <span>
                                                        Hạn nộp hiện tại: {dayjs(item.homework.assignee_deadline).format('DD/MM/YYYY HH:mm')}
                                                    </span>
                                                )}
                                            </div>
                                        </Card>
                                    )}
                                    {item.meeting_id && (
                                        <Card size="small" className="bg-purple-50/30 border-purple-100 rounded-lg">
                                            <Title level={5} className="mb-1! text-purple-700">
                                                <Space>
                                                    <ClockCircleOutlined />
                                                    <span>{item.meeting?.title || `Buổi sinh hoạt #${item.meeting_id}`}</span>
                                                </Space>
                                            </Title>
                                            <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-gray-500">
                                                <span>Mã buổi: #{item.meeting_id}</span>
                                                {item.meeting && (
                                                    <span>
                                                        {formatMeetingRange(item.meeting.start_time, item.meeting.end_time)}
                                                    </span>
                                                )}
                                            </div>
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
                                    {decidedByName}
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
                                    {cancelledByName}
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
