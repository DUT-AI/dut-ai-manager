import { useState } from 'react';
import {
    Card,
    List,
    Badge,
    Typography,
    Empty,
    Drawer,
    Descriptions,
    Divider,
    Modal,
    Input,
    Button,
    Tag,
    message
} from 'antd';
import {
    WarningOutlined,
    UndoOutlined
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type { ViolationResponse } from '@/features/violations/types/violation.types';
import {
    getViolationEntryTypeColor,
    getViolationEntryTypeLabel,
} from '@/features/violations';
import { violationService } from '@/features/violations/services/violation.service';

const { Text } = Typography;
const { TextArea } = Input;

interface Props {
    data: ViolationResponse[];
    onRefresh: () => void;
}

export const ViolationSection = ({ data, onRefresh }: Props) => {
    const [detailItem, setDetailItem] = useState<ViolationResponse | null>(null);
    const [drawerOpen, setDrawerOpen] = useState(false);
    const [waiveItem, setWaiveItem] = useState<ViolationResponse | null>(null);
    const [waiveReason, setWaiveReason] = useState('');
    const [waiveLoading, setWaiveLoading] = useState(false);

    const handleWaive = async () => {
        if (!waiveItem) return;
        if (!waiveReason.trim()) {
            message.warning('Vui lòng nhập lý do gỡ phạt');
            return;
        }
        try {
            setWaiveLoading(true);
            await violationService.waiveViolation(waiveItem.id, { reason: waiveReason.trim() });
            message.success('Đã gỡ phạt vi phạm');
            setWaiveItem(null);
            setWaiveReason('');
            onRefresh();
        } catch {
            message.error('Gỡ phạt thất bại');
        } finally {
            setWaiveLoading(false);
        }
    };

    const openDetail = (item: ViolationResponse) => {
        setDetailItem(item);
        setDrawerOpen(true);
    };

    return (
        <section>
            <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                    <WarningOutlined className="text-red-500" />
                    <Text strong className="uppercase tracking-wider text-sm">Vi phạm</Text>
                    <Badge count={data.length} color="#ef4444" offset={[2, 0]} />
                </div>
            </div>

            {data.length ? (
                <List
                    dataSource={data}
                    renderItem={(item) => (
                        <Card
                            size="small"
                            className="mb-3 border-l-4 border-l-red-400 bg-red-50/20 hover:shadow-sm transition-shadow cursor-pointer"
                            onClick={() => openDetail(item)}
                        >
                            <div className="flex justify-between items-center mb-1">
                                <div className="flex items-center gap-2">
                                    <Tag color={getViolationEntryTypeColor(item.entry_type)}>
                                        {getViolationEntryTypeLabel(item.entry_type)}
                                    </Tag>
                                    <Text strong type={item.weight_delta >= 0 ? 'danger' : 'success'}>
                                        {item.weight_delta >= 0 ? `+${item.weight_delta}` : item.weight_delta}
                                    </Text>
                                </div>
                                {item.entry_type === 'CHARGE' && (
                                    <div role="presentation" onClick={(e) => e.stopPropagation()} onKeyDown={(e) => e.stopPropagation()}>
                                        <Button
                                            size="small"
                                            icon={<UndoOutlined />}
                                            onClick={() => {
                                                setWaiveItem(item);
                                                setWaiveReason('');
                                            }}
                                        >
                                            Gỡ phạt
                                        </Button>
                                    </div>
                                )}
                            </div>
                            <Text className="block text-sm text-gray-600 mb-1">{item.user?.name || `User #${item.user_id}`}</Text>
                            <Text className="block text-sm text-gray-700 line-clamp-2">{item.reason}</Text>
                            <div className="mt-2 pt-2 border-t border-red-100 flex justify-between items-center text-[10px] text-gray-400">
                                <span>Tham chiếu: {item.reference_entry_id ?? '--'}</span>
                                <span>{dayjs(item.occurred_at).format('DD/MM HH:mm')}</span>
                            </div>
                        </Card>
                    )}
                />
            ) : (
                <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description={<span className="text-xs text-gray-400">Tuyệt vời! Không có vi phạm</span>}
                />
            )}

            <Drawer
                title="Chi tiết vi phạm"
                open={drawerOpen}
                onClose={() => setDrawerOpen(false)}
                width={400}
            >
                {detailItem && (
                    <div className="flex flex-col gap-4">
                        <Descriptions column={1} size="small" bordered>
                            <Descriptions.Item label="Thành viên">
                                <Text strong>{detailItem.user?.name || `User #${detailItem.user_id}`}</Text>
                            </Descriptions.Item>
                            <Descriptions.Item label="Loại">
                                <Tag color={getViolationEntryTypeColor(detailItem.entry_type)}>
                                    {getViolationEntryTypeLabel(detailItem.entry_type)}
                                </Tag>
                            </Descriptions.Item>
                            <Descriptions.Item label="Trọng số">
                                {detailItem.weight_delta >= 0 ? `+${detailItem.weight_delta}` : detailItem.weight_delta}
                            </Descriptions.Item>
                            <Descriptions.Item label="Thời gian">
                                {dayjs(detailItem.occurred_at).format('DD/MM/YYYY HH:mm')}
                            </Descriptions.Item>
                        </Descriptions>

                        <Divider style={{ textAlign: 'left' }} className="!mb-2">Lý do vi phạm</Divider>
                        <div className="bg-red-50 p-4 rounded-lg border border-red-100 text-gray-700 whitespace-pre-wrap">
                            {detailItem.reason}
                        </div>

                        <Divider style={{ textAlign: 'left' }} className="!mb-2">Thông tin hệ thống</Divider>
                        <Descriptions column={1} size="small" className="text-gray-500">
                            <Descriptions.Item label="Tham chiếu">{detailItem.reference_entry_id ?? '--'}</Descriptions.Item>
                            <Descriptions.Item label="Nguồn">{detailItem.source_type} {detailItem.source_id ?? ''}</Descriptions.Item>
                        </Descriptions>
                    </div>
                )}
            </Drawer>

            <Modal
                title="Gỡ phạt vi phạm"
                open={waiveItem !== null}
                onCancel={() => {
                    setWaiveItem(null);
                    setWaiveReason('');
                }}
                onOk={handleWaive}
                confirmLoading={waiveLoading}
                okText="Gỡ phạt"
                cancelText="Hủy"
                destroyOnClose
            >
                <div className="mb-3 text-sm text-gray-600">
                    Vi phạm #{waiveItem?.id} của {waiveItem?.user?.name || `User #${waiveItem?.user_id}`}
                </div>
                <TextArea
                    rows={3}
                    value={waiveReason}
                    onChange={(e) => setWaiveReason(e.target.value)}
                    placeholder="Nhập lý do gỡ phạt"
                />
            </Modal>
        </section>
    );
};
