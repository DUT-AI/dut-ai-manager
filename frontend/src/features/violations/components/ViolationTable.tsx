import { Table, Space, Avatar, Typography, Button, Tag } from 'antd';
import { UserOutlined, CalendarOutlined, UndoOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import type { TablePaginationConfig } from 'antd';
import type { ViolationResponse } from '@/features/violations/types/violation.types';
import {
    getViolationEntryTypeColor,
    getViolationEntryTypeLabel,
} from '@/features/violations/constants/violationLabels';

const { Title, Text } = Typography;

interface ViolationTableProps {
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
    const columns = [
        {
            title: 'Thành viên',
            key: 'user',
            width: 220,
            render: (_: unknown, record: ViolationResponse) => (
                <Space>
                    <Avatar
                        icon={<UserOutlined />}
                        className="bg-linear-to-br from-red-500 to-orange-500 shadow-sm"
                        size="small"
                    />
                    <div>
                        <Title level={5} className="!mb-0 text-sm whitespace-nowrap">
                            {userNameById[record.user_id] || `User #${record.user_id}`}
                        </Title>
                    </div>
                </Space>
            ),
        },
        {
            title: 'Loại',
            dataIndex: 'entry_type',
            key: 'entry_type',
            width: 130,
            render: (entryType: string) => (
                <Tag color={getViolationEntryTypeColor(entryType)}>
                    {getViolationEntryTypeLabel(entryType)}
                </Tag>
            ),
        },
        {
            title: 'Trọng số',
            dataIndex: 'weight_delta',
            key: 'weight_delta',
            width: 100,
            render: (delta: number) => (
                <Text strong type={delta >= 0 ? 'danger' : 'success'}>{delta >= 0 ? `+${delta}` : delta}</Text>
            ),
        },
        {
            title: 'Lý do vi phạm',
            dataIndex: 'reason',
            key: 'reason',
            render: (reason: string) => (
                <div className="py-1">
                    <Text className="block whitespace-pre-wrap break-words text-gray-700 leading-relaxed font-normal">
                        {reason}
                    </Text>
                </div>
            ),
        },
        {
            title: 'Thời gian',
            dataIndex: 'occurred_at',
            key: 'occurred_at',
            width: 200,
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
            width: 100,
            align: 'center' as const,
            render: (_: unknown, record: ViolationResponse) => (
                <Space onClick={(e) => e.stopPropagation()}>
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
                </Space>
            ),
        },
    ];

    const rowSelection = canUpdate && onSelectionChange ? {
        selectedRowKeys,
        onChange: (keys: React.Key[]) => onSelectionChange(keys as number[]),
        getCheckboxProps: (record: ViolationResponse) => ({
            disabled: record.entry_type !== 'CHARGE',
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
