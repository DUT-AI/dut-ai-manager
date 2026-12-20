import { useState } from 'react';
import {
    Card,
    List,
    Tag,
    Badge,
    Typography,
    Empty,
    Drawer,
    Descriptions,
    Divider,
    Modal,
    Input,
    Button,
    message,
} from 'antd';
import {
    FileTextOutlined,
    ClockCircleOutlined,
    StopOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type { PermissionRequestResponse } from '@/features/activity/types/activity.types';
import { permissionService } from '@/features/rbac/services/permission.service';
import { STATUS_COLORS, STATUS_LABELS } from '@/features/rbac/components/permissions/constants';

const { Text } = Typography;
const { TextArea } = Input;

interface Props {
    data: PermissionRequestResponse[];
    onRefresh: () => void;
}

export const PermissionRequestSection = ({ data, onRefresh }: Props) => {
    const [detailItem, setDetailItem] = useState<PermissionRequestResponse | null>(null);
    const [drawerOpen, setDrawerOpen] = useState(false);
    const [cancelItem, setCancelItem] = useState<PermissionRequestResponse | null>(null);
    const [cancelReason, setCancelReason] = useState('');
    const [cancelLoading, setCancelLoading] = useState(false);

    const handleCancel = async () => {
        if (!cancelItem) return;
        if (!cancelReason.trim()) {
            message.warning('Vui lòng nhập lý do hủy đơn');
            return;
        }
        try {
            setCancelLoading(true);
            await permissionService.cancelPermission(cancelItem.id, { cancel_reason: cancelReason.trim() });
            message.success('Đã hủy đơn xin phép');
            setCancelItem(null);
            setCancelReason('');
            onRefresh();
        } catch {
            message.error('Hủy đơn thất bại');
        } finally {
            setCancelLoading(false);
        }
    };

    const openDetail = (item: PermissionRequestResponse) => {
        setDetailItem(item);
        setDrawerOpen(true);
    };

    return (
        <section>
            <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                    <FileTextOutlined className="text-blue-500" />
                    <Text strong className="uppercase tracking-wider text-sm">Đơn xin phép</Text>
                    <Badge count={data.length} color="#3b82f6" offset={[2, 0]} />
                </div>
            </div>

            {data.length ? (
                <List
                    dataSource={data}
                    renderItem={(item) => {
                        const canCancel = item.status === 'SUBMITTED' || item.status === 'APPROVED';
                        return (
                            <Card
                                size="small"
                                className="mb-3 border-l-4 border-l-blue-400 bg-blue-50/20 hover:shadow-sm transition-shadow cursor-pointer"
                                onClick={() => openDetail(item)}
                            >
                                <div className="flex justify-between items-start mb-2">
                                    <div className="flex items-center gap-2 flex-wrap">
                                        <Tag color="blue">{item.category.toUpperCase()}</Tag>
                                        <Tag color={STATUS_COLORS[item.status.toLowerCase()] || 'default'}>
                                            {STATUS_LABELS[item.status.toLowerCase()] || item.status}
                                        </Tag>
                                    </div>
                                    {canCancel && (
                                        <div role="presentation" onClick={(e) => e.stopPropagation()} onKeyDown={(e) => e.stopPropagation()}>
                                            <Button
                                                size="small"
                                                icon={<StopOutlined />}
                                                onClick={() => {
                                                    setCancelItem(item);
                                                    setCancelReason('');
                                                }}
                                            >
                                                Hủy
                                            </Button>
                                        </div>
                                    )}
                                </div>
                                <div className="flex items-center text-gray-500 text-xs mb-2">
                                    <ClockCircleOutlined className="mr-1" />
                                    {item.start_time ? dayjs(item.start_time).format('DD/MM/YYYY HH:mm') : 'N/A'}
                                </div>
                                <Text className="block text-sm text-gray-700 line-clamp-2">{item.note}</Text>
                                <div className="mt-2 pt-2 border-t border-blue-100 flex justify-between items-center text-[10px] text-gray-400">
                                    <span>Người gửi: {item.user?.name || `User #${item.user_id}`}</span>
                                    <span>{dayjs(item.created_at).format('DD/MM HH:mm')}</span>
                                </div>
                            </Card>
                        );
                    }}
                />
            ) : (
                <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description={<span className="text-xs text-gray-400">Không có đơn xin phép</span>}
                />
            )}

            <Drawer
                title="Chi tiết đơn xin phép"
                open={drawerOpen}
                onClose={() => setDrawerOpen(false)}
                width={400}
            >
                {detailItem && (
                    <div className="flex flex-col gap-4">
                        <Descriptions column={1} size="small" bordered>
                            <Descriptions.Item label="Loại">
                                <Tag color="blue">{detailItem.category.toUpperCase()}</Tag>
                            </Descriptions.Item>
                            <Descriptions.Item label="Trạng thái">
                                <Tag color={STATUS_COLORS[detailItem.status.toLowerCase()] || 'default'}>
                                    {STATUS_LABELS[detailItem.status.toLowerCase()] || detailItem.status}
                                </Tag>
                            </Descriptions.Item>
                            <Descriptions.Item label="Thời gian">
                                {detailItem.start_time ? dayjs(detailItem.start_time).format('DD/MM/YYYY HH:mm') : 'N/A'}
                            </Descriptions.Item>
                            <Descriptions.Item label="Người gửi">
                                {detailItem.user?.name || `User #${detailItem.user_id}`}
                            </Descriptions.Item>
                        </Descriptions>

                        <Divider style={{ textAlign: 'left' }} className="mb-2!">Nội dung / Lý do</Divider>
                        <div className="bg-gray-50 p-4 rounded-lg border border-gray-100 text-gray-700 whitespace-pre-wrap">
                            {detailItem.note}
                        </div>

                        <Divider style={{ textAlign: 'left' }} className="mb-2!">Thông tin hệ thống</Divider>
                        <Descriptions column={1} size="small" className="text-gray-500">
                            <Descriptions.Item label="Ngày tạo">{dayjs(detailItem.created_at).format('DD/MM/YYYY HH:mm:ss')}</Descriptions.Item>
                        </Descriptions>
                    </div>
                )}
            </Drawer>

            <Modal
                title="Hủy đơn xin phép"
                open={cancelItem !== null}
                onCancel={() => {
                    setCancelItem(null);
                    setCancelReason('');
                }}
                onOk={handleCancel}
                confirmLoading={cancelLoading}
                okText="Hủy đơn"
                cancelText="Không"
                okButtonProps={{ danger: true }}
                destroyOnClose
            >
                <div className="mb-3 text-sm text-gray-600">
                    Đơn #{cancelItem?.id} ({cancelItem?.category})
                </div>
                <TextArea
                    rows={3}
                    value={cancelReason}
                    onChange={(e) => setCancelReason(e.target.value)}
                    placeholder="Nhập lý do hủy đơn"
                />
            </Modal>
        </section>
    );
};
