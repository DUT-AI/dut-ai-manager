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
    PlusCircleOutlined,
    UndoOutlined
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type { BonusPointResponse } from '@/features/activity/types/activity.types';
import { bonusPointService } from '@/features/activity/services/bonus-point.service';

const { Text } = Typography;
const { TextArea } = Input;

interface Props {
    data: BonusPointResponse[];
    onRefresh: () => void;
}

export const BonusPointSection = ({ data, onRefresh }: Props) => {
    const [detailItem, setDetailItem] = useState<BonusPointResponse | null>(null);
    const [drawerOpen, setDrawerOpen] = useState(false);
    const [reverseItem, setReverseItem] = useState<BonusPointResponse | null>(null);
    const [reverseReason, setReverseReason] = useState('');
    const [reverseLoading, setReverseLoading] = useState(false);

    const handleReverse = async () => {
        if (!reverseItem) return;
        if (!reverseReason.trim()) {
            message.warning('Vui lòng nhập lý do hoàn tác');
            return;
        }
        try {
            setReverseLoading(true);
            await bonusPointService.reverseBonusPoint(reverseItem.id, { reason: reverseReason.trim() });
            message.success('Đã hoàn tác điểm cộng');
            setReverseItem(null);
            setReverseReason('');
            onRefresh();
        } catch {
            message.error('Hoàn tác thất bại');
        } finally {
            setReverseLoading(false);
        }
    };

    const openDetail = (item: BonusPointResponse) => {
        setDetailItem(item);
        setDrawerOpen(true);
    };

    return (
        <section>
            <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                    <PlusCircleOutlined className="text-green-500" />
                    <Text strong className="uppercase tracking-wider text-sm">Điểm cộng</Text>
                    <Badge count={data.length} color="#10b981" offset={[2, 0]} />
                </div>
            </div>

            {data.length ? (
                <List
                    dataSource={data}
                    renderItem={(item) => (
                        <Card
                            size="small"
                            className="mb-3 border-l-4 border-l-green-400 bg-green-50/20 hover:shadow-sm transition-shadow cursor-pointer"
                            onClick={() => openDetail(item)}
                        >
                            <div className="flex justify-between items-center mb-1">
                                <div className="flex items-center gap-2">
                                    <Tag color={item.entry_type === 'REVERSAL' ? 'red' : 'green'}>{item.entry_type}</Tag>
                                    <Text strong type={item.entry_type === 'REVERSAL' ? 'danger' : 'success'}>
                                        {item.entry_type === 'REVERSAL' ? `-${item.points}` : `+${item.points}`} Điểm
                                    </Text>
                                </div>
                                {item.entry_type === 'AWARD' && (
                                    <div role="presentation" onClick={(e) => e.stopPropagation()} onKeyDown={(e) => e.stopPropagation()}>
                                        <Button
                                            size="small"
                                            icon={<UndoOutlined />}
                                            onClick={() => {
                                                setReverseItem(item);
                                                setReverseReason('');
                                            }}
                                        >
                                            Hoàn tác
                                        </Button>
                                    </div>
                                )}
                            </div>
                            <Text className="block text-sm text-gray-600 mb-1">{item.user?.name || `User #${item.user_id}`}</Text>
                            <Text className="block text-sm text-gray-700 line-clamp-2">{item.reason}</Text>
                            <div className="mt-2 pt-2 border-t border-green-100 flex justify-between items-center text-[10px] text-gray-400">
                                <span>Hoạt động: {item.activity_type}</span>
                                <span>{dayjs(item.occurred_at).format('DD/MM HH:mm')}</span>
                            </div>
                        </Card>
                    )}
                />
            ) : (
                <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description={<span className="text-xs text-gray-400">Chưa có điểm cộng</span>}
                />
            )}

            <Drawer
                title="Chi tiết điểm cộng"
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
                                <Tag color={detailItem.entry_type === 'REVERSAL' ? 'red' : 'green'}>{detailItem.entry_type}</Tag>
                            </Descriptions.Item>
                            <Descriptions.Item label="Hoạt động">{detailItem.activity_type}</Descriptions.Item>
                            <Descriptions.Item label="Điểm số">
                                <Text strong className="text-green-600">
                                    {detailItem.entry_type === 'REVERSAL' ? `-${detailItem.points}` : `+${detailItem.points}`}
                                </Text>
                            </Descriptions.Item>
                            <Descriptions.Item label="Ngày">
                                {dayjs(detailItem.occurred_at).format('DD/MM/YYYY HH:mm')}
                            </Descriptions.Item>
                        </Descriptions>

                        <Divider style={{ textAlign: 'left' }} className="mb-2!">Lý do</Divider>
                        <div className="bg-green-50 p-4 rounded-lg border border-green-100 text-gray-700 whitespace-pre-wrap">
                            {detailItem.reason}
                        </div>

                        <Divider style={{ textAlign: 'left' }} className="mb-2!">Thông tin hệ thống</Divider>
                        <Descriptions column={1} size="small" className="text-gray-500">
                            <Descriptions.Item label="Tham chiếu">{detailItem.reference_entry_id ?? '--'}</Descriptions.Item>
                            <Descriptions.Item label="Ghi nhận lúc">{dayjs(detailItem.occurred_at).format('DD/MM/YYYY HH:mm:ss')}</Descriptions.Item>
                        </Descriptions>
                    </div>
                )}
            </Drawer>

            <Modal
                title="Hoàn tác điểm cộng"
                open={reverseItem !== null}
                onCancel={() => {
                    setReverseItem(null);
                    setReverseReason('');
                }}
                onOk={handleReverse}
                confirmLoading={reverseLoading}
                okText="Hoàn tác"
                cancelText="Hủy"
                destroyOnClose
            >
                <div className="mb-3 text-sm text-gray-600">
                    Điểm cộng #{reverseItem?.id} của {reverseItem?.user?.name || `User #${reverseItem?.user_id}`}
                </div>
                <TextArea
                    rows={3}
                    value={reverseReason}
                    onChange={(e) => setReverseReason(e.target.value)}
                    placeholder="Nhập lý do hoàn tác"
                />
            </Modal>
        </section>
    );
};
