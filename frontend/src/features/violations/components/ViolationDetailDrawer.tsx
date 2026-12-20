import { Drawer, Space, Descriptions, Avatar, Typography, Divider, Button, Tag } from 'antd';
import { InfoCircleOutlined, UserOutlined, UndoOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import type { ViolationResponse } from '@/features/violations/types/violation.types';
import {
    getViolationEntryTypeColor,
    getViolationEntryTypeLabel,
} from '@/features/violations/constants/violationLabels';
import { useViolationBalance } from '@/features/violations/hooks/useViolations';

const { Text } = Typography;

interface ViolationDetailDrawerProps {
    isOpen: boolean;
    onClose: () => void;
    detailItem: ViolationResponse | null;
    userNameById?: Record<number, string>;
    canUpdate: boolean;
    onWaive: (item: ViolationResponse) => void;
    isMobile?: boolean;
}

const ViolationDetailDrawer = ({
    isOpen,
    onClose,
    detailItem,
    userNameById = {},
    canUpdate,
    onWaive,
    isMobile
}: ViolationDetailDrawerProps) => {
    const { data: balance } = useViolationBalance(detailItem?.user_id, isOpen && !!detailItem?.user_id);

    return (
        <Drawer
            title={
                <Space>
                    <InfoCircleOutlined className="text-red-500" />
                    <span>Chi tiết Vi phạm</span>
                </Space>
            }
            placement="right"
            onClose={onClose}
            open={isOpen}
            width={isMobile ? '100%' : 500}
        >
            {detailItem && (
                <div className="flex flex-col h-full">
                    <div className="flex-1">
                        <Descriptions column={1} bordered size="small" className="mb-6">
                            <Descriptions.Item label="Thành viên">
                                <Space>
                                    <Avatar icon={<UserOutlined />} size="small" />
                                    <Text strong>{userNameById[detailItem.user_id] || `User #${detailItem.user_id}`}</Text>
                                </Space>
                            </Descriptions.Item>
                            <Descriptions.Item label="Loại ghi nhận">
                                <Tag color={getViolationEntryTypeColor(detailItem.entry_type)}>
                                    {getViolationEntryTypeLabel(detailItem.entry_type)}
                                </Tag>
                            </Descriptions.Item>
                            <Descriptions.Item label="Trọng số">
                                <Text strong type={detailItem.weight_delta >= 0 ? 'danger' : 'success'}>
                                    {detailItem.weight_delta >= 0 ? `+${detailItem.weight_delta}` : detailItem.weight_delta}
                                </Text>
                            </Descriptions.Item>
                            <Descriptions.Item label="Thời gian">
                                {dayjs(detailItem.occurred_at).format('DD/MM/YYYY HH:mm')}
                            </Descriptions.Item>
                        </Descriptions>

                        {balance && (
                            <>
                                <Divider style={{ textAlign: 'left' }} className="mb-4!">Tổng hợp vi phạm</Divider>
                                <div className="mb-6 flex flex-wrap gap-2">
                                    <Tag color="red">Đang hiệu lực: {balance.active_violation_count}</Tag>
                                    <Tag color="orange">Đã ghi nhận: {balance.total_charges}</Tag>
                                    <Tag color="green">Đã gỡ phạt: {balance.total_waivers}</Tag>
                                </div>
                            </>
                        )}

                        <Divider style={{ textAlign: 'left' }} className="mb-4!">Lý do / Nội dung</Divider>
                        <div className="bg-red-50 p-4 rounded-lg border border-red-100 text-gray-700 whitespace-pre-wrap">
                            {detailItem.reason}
                        </div>

                        <Divider style={{ textAlign: 'left' }} className="mb-4!">Thông tin hệ thống</Divider>
                        <Descriptions column={1} size="small" className="text-gray-500">
                            <Descriptions.Item label="Tham chiếu">
                                {detailItem.reference_entry_id ?? '--'}
                            </Descriptions.Item>
                            <Descriptions.Item label="Nguồn">
                                {detailItem.source_type} {detailItem.source_id ?? ''}
                            </Descriptions.Item>
                            <Descriptions.Item label="Ghi nhận lúc">
                                {dayjs(detailItem.occurred_at).format('DD/MM/YYYY HH:mm:ss')}
                            </Descriptions.Item>
                        </Descriptions>
                    </div>

                    <div className="pt-4 border-t border-gray-100 flex justify-end gap-2">
                        {canUpdate && detailItem.entry_type === 'CHARGE' && (
                            <Button
                                icon={<UndoOutlined />}
                                onClick={() => onWaive(detailItem)}
                            >
                                Gỡ phạt
                            </Button>
                        )}
                    </div>
                </div>
            )}
        </Drawer>
    );
};

export default ViolationDetailDrawer;
