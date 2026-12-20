import { Card, Space, List, Avatar, Typography, Button, Checkbox, Tag } from 'antd';
import { CalendarOutlined, UserOutlined, UndoOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import type { ViolationResponse } from '@/features/violations/types/violation.types';
import {
    getViolationEntryTypeColor,
    getViolationEntryTypeLabel,
} from '@/features/violations/constants/violationLabels';

const { Text } = Typography;

interface ViolationMobileListProps {
    violations: ViolationResponse[];
    isLoading: boolean;
    userNameById?: Record<number, string>;
    canUpdate: boolean;
    selectedRowKeys?: number[];
    onSelectionChange?: (keys: number[]) => void;
    onViewDetail: (item: ViolationResponse) => void;
    onWaive: (item: ViolationResponse) => void;
}

const ViolationMobileList = ({
    violations,
    isLoading,
    userNameById = {},
    canUpdate,
    selectedRowKeys = [],
    onSelectionChange,
    onViewDetail,
    onWaive
}: ViolationMobileListProps) => (
    <div className="mt-4 px-3">
        <List
            dataSource={violations}
            loading={isLoading}
            split={false}
            renderItem={(record) => (
                <List.Item className="px-2 !mb-4 !border-0">
                    <Card
                        className={`w-full shadow-sm border overflow-hidden transition-colors ${
                            selectedRowKeys.includes(record.id)
                                ? 'border-red-300 bg-red-50/20'
                                : 'border-gray-100'
                        }`}
                        styles={{ body: { padding: '16px' } }}
                        onClick={() => onViewDetail(record)}
                    >
                        <div className="flex items-center justify-between mb-4">
                            <Space className="text-gray-400 text-xs">
                                <CalendarOutlined />
                                <span>{dayjs(record.occurred_at).format('DD/MM/YYYY HH:mm')}</span>
                            </Space>
                            {canUpdate && onSelectionChange && record.entry_type === 'CHARGE' && (
                                <div onClick={(e) => e.stopPropagation()}>
                                    <Checkbox
                                        checked={selectedRowKeys.includes(record.id)}
                                        onChange={(e) => {
                                            const next = e.target.checked
                                                ? [...selectedRowKeys, record.id]
                                                : selectedRowKeys.filter((k) => k !== record.id);
                                            onSelectionChange(next);
                                        }}
                                    />
                                </div>
                            )}
                        </div>

                        <div className="flex items-center gap-3 mb-4">
                            <Avatar
                                icon={<UserOutlined />}
                                className="bg-linear-to-br from-red-500 to-orange-500 shadow-sm shrink-0"
                                size="large"
                            />
                            <div className="flex flex-col min-w-0 flex-1">
                                <Text strong className="truncate text-base">
                                    {userNameById[record.user_id] || `User #${record.user_id}`}
                                </Text>
                                <div className="flex items-center gap-2 mt-1">
                                    <Tag color={getViolationEntryTypeColor(record.entry_type)}>
                                        {getViolationEntryTypeLabel(record.entry_type)}
                                    </Tag>
                                    <Text strong type={record.weight_delta >= 0 ? 'danger' : 'success'}>
                                        {record.weight_delta >= 0 ? `+${record.weight_delta}` : record.weight_delta}
                                    </Text>
                                </div>
                                <Text type="danger" className="text-xs italic whitespace-normal break-words">
                                    {record.reason}
                                </Text>
                            </div>
                        </div>

                        <div
                            role="presentation"
                            className="flex justify-end items-center pt-3 border-t border-gray-50 bg-gray-50 -mx-4 -mb-4 px-4 py-3 gap-2"
                            onClick={(e) => e.stopPropagation()}
                            onKeyDown={(e) => e.stopPropagation()}
                        >
                            {record.entry_type === 'CHARGE' && (
                                <Button
                                    icon={<UndoOutlined />}
                                    size="small"
                                    onClick={() => onWaive(record)}
                                    disabled={!canUpdate}
                                >
                                    Gỡ phạt
                                </Button>
                            )}
                        </div>
                    </Card>
                </List.Item>
            )}
        />
    </div>
);

export default ViolationMobileList;
