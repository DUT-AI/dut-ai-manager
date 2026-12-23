import { Table, Space, Avatar, Typography, Button, Tag } from 'antd';
import { UserOutlined, CalendarOutlined, UndoOutlined, CheckCircleOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import type { TablePaginationConfig } from 'antd';
import type { ViolationResponse } from '@/features/violations/types/violation.types';
import {
    getViolationEntryTypeColor,
    getViolationEntryTypeLabel,
} from '@/features/violations/constants/violationLabels';

const { Title, Text } = Typography;

interface ViolationTableProps {
    viewMode?: 'violations' | 'ledger';
    violations: ViolationResponse[];
    isLoading: boolean;
    paginationProps?: TablePaginationConfig;
    userNameById?: Record<number, string>;
    canUpdate: boolean;
    selectedRowKeys?: number[];
    onSelectionChange?: (keys: number[]) => void;
    onWaive: (item: ViolationResponse) => void;
    onRowClick: (item: ViolationResponse) => void;
}

const ViolationTable = ({
    viewMode = 'violations',
    violations,
    isLoading,
    paginationProps,
    userNameById = {},
    canUpdate,
    selectedRowKeys = [],
    onSelectionChange,
    onWaive,
    onRowClick
}: ViolationTableProps) => {
    const isLedgerMode = viewMode === 'ledger';

    const columns = isLedgerMode
        ? [
            {
                title: 'Thành viên',
                key: 'user',
                width: 220,
                render: (_: unknown, record: ViolationResponse) => (
                    <Space>
                        <Avatar
                            src={record.user?.avatar_url || undefined}
                            icon={<UserOutlined />}
                            className="bg-linear-to-br from-red-500 to-orange-500 shadow-sm"
                            size="small"
                        />
                        <Title level={5} className="!mb-0 text-sm whitespace-nowrap">
                            {record.user?.name || userNameById[record.user_id] || `User #${record.user_id}`}
                        </Title>
                    </Space>
                ),
            },
            {
                title: 'Loại ghi nhận',
                dataIndex: 'entry_type',
                key: 'entry_type',
                width: 140,
                render: (entryType: string) => (
                    <Tag color={getViolationEntryTypeColor(entryType)}>
                        {getViolationEntryTypeLabel(entryType)}
                    </Tag>
                ),
            },
            {
                title: 'Biến động',
                dataIndex: 'weight_delta',
                key: 'weight_delta',
                width: 100,
                render: (delta: number) => (
                    <Text strong type={delta >= 0 ? 'danger' : 'success'}>
                        {delta >= 0 ? `+${delta}` : delta}
                    </Text>
                ),
            },
            {
                title: 'Lý do',
                dataIndex: 'reason',
                key: 'reason',
                render: (reason: string, record: ViolationResponse) => (
                    <div className="py-1">
                        <Text className="block whitespace-pre-wrap break-words text-gray-700 leading-relaxed font-normal">
                            {reason}
                        </Text>
                        {record.reference_entry_id && (
                            <Text type="secondary" className="text-xs">
                                Đối ứng cho vi phạm #{record.reference_entry_id}
                            </Text>
                        )}
                    </div>
                ),
            },
            {
                title: 'Thời gian',
                dataIndex: 'occurred_at',
                key: 'occurred_at',
                width: 180,
                render: (occurredAt: string) => (
                    <Space className="whitespace-nowrap text-gray-600">
                        <CalendarOutlined className="text-gray-400" />
                        <Text>{dayjs(occurredAt).format('DD/MM/YYYY HH:mm')}</Text>
                    </Space>
                ),
            },
        ]
        : [
            {
                title: 'Thành viên',
                key: 'user',
                width: 220,
                render: (_: unknown, record: ViolationResponse) => (
                    <Space>
                        <Avatar
                            src={record.user?.avatar_url || undefined}
                            icon={<UserOutlined />}
                            className={
                                record.is_waived
                                    ? 'bg-gray-300 shadow-xs'
                                    : 'bg-linear-to-br from-red-500 to-orange-500 shadow-sm'
                            }
                            size="small"
                        />
                        <Title level={5} className="!mb-0 text-sm whitespace-nowrap">
                            {record.user?.name || userNameById[record.user_id] || `User #${record.user_id}`}
                        </Title>
                    </Space>
                ),
            },
            {
                title: 'Trạng thái',
                key: 'status',
                width: 140,
                render: (_: unknown, record: ViolationResponse) =>
                    record.is_waived ? (
                        <Tag color="green" icon={<CheckCircleOutlined />}>
                            Đã gỡ phạt
                        </Tag>
                    ) : (
                        <Tag color="red">Đang hiệu lực</Tag>
                    ),
            },
            {
                title: 'Lý do vi phạm',
                dataIndex: 'reason',
                key: 'reason',
                render: (reason: string, record: ViolationResponse) => (
                    <div className="py-1 space-y-1">
                        <Text
                            className={`block whitespace-pre-wrap break-words leading-relaxed font-normal ${
                                record.is_waived ? 'text-gray-400 line-through' : 'text-gray-700'
                            }`}
                        >
                            {reason}
                        </Text>
                        {record.is_waived && (
                            <Text type="success" className="block text-xs">
                                Đã gỡ phạt{record.waiver_reason ? `: ${record.waiver_reason}` : ''}
                                {record.waived_at ? ` (${dayjs(record.waived_at).format('DD/MM/YYYY HH:mm')})` : ''}
                            </Text>
                        )}
                    </div>
                ),
            },
            {
                title: 'Thời gian',
                dataIndex: 'occurred_at',
                key: 'occurred_at',
                width: 180,
                render: (occurredAt: string) => (
                    <Space className="whitespace-nowrap text-gray-600">
                        <CalendarOutlined className="text-gray-400" />
                        <Text>{dayjs(occurredAt).format('DD/MM/YYYY HH:mm')}</Text>
                    </Space>
                ),
            },
            {
                title: 'Thao tác',
                key: 'actions',
                width: 110,
                align: 'center' as const,
                render: (_: unknown, record: ViolationResponse) => (
                    <Space onClick={(e) => e.stopPropagation()}>
                        {record.entry_type === 'CHARGE' && !record.is_waived ? (
                            <Button
                                icon={<UndoOutlined />}
                                size="small"
                                onClick={() => onWaive(record)}
                                disabled={!canUpdate}
                            >
                                Gỡ phạt
                            </Button>
                        ) : (
                            <Text type="secondary" className="text-xs">--</Text>
                        )}
                    </Space>
                ),
            },
        ];

    const rowSelection = !isLedgerMode && canUpdate && onSelectionChange ? {
        selectedRowKeys,
        onChange: (keys: React.Key[]) => onSelectionChange(keys as number[]),
        getCheckboxProps: (record: ViolationResponse) => ({
            disabled: record.entry_type !== 'CHARGE' || Boolean(record.is_waived),
        }),
    } : undefined;

    return (
        <Table
            columns={columns}
            dataSource={violations}
            rowKey="id"
            loading={isLoading}
            rowSelection={rowSelection}
            className="border border-gray-100 rounded-lg custom-table cursor-pointer"
            pagination={paginationProps}
            onRow={(record) => ({
                onClick: () => onRowClick(record),
                style: { cursor: 'pointer' }
            })}
        />
    );
};

export default ViolationTable;
