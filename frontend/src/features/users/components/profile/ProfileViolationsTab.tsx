import React, { useMemo, useState } from 'react';
import { Table, Modal, Descriptions, Tag, Typography } from 'antd';
import { WarningOutlined } from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import dayjs from 'dayjs';
import type { Dayjs } from 'dayjs';
import {
    useViolations,
    useViolationBalance,
    getViolationEntryTypeColor,
    getViolationEntryTypeLabel,
} from '@/features/violations';
import type { ViolationResponse } from '@/features/violations/types/violation.types';
import MonthFilterBar from './MonthFilterBar';

const { Text } = Typography;

interface ProfileViolationsTabProps {
    userId: number;
    isActive: boolean;
}

export const ProfileViolationsTab: React.FC<ProfileViolationsTabProps> = ({
    userId,
    isActive
}) => {
    const [selectedDate, setSelectedDate] = useState<Dayjs | null>(null);
    const [selectedViolation, setSelectedViolation] = useState<ViolationResponse | null>(null);

    const { data: violationsResult, isLoading } = useViolations({
        userId,
        month: selectedDate ? selectedDate.month() + 1 : undefined,
        year: selectedDate ? selectedDate.year() : undefined,
        enabled: isActive && !!userId,
    });

    const { data: balance } = useViolationBalance(userId, isActive && !!userId);

    const sortedViolations = useMemo(() => {
        const violations = violationsResult?.data ?? [];
        return [...violations].sort((a, b) => dayjs(b.occurred_at).valueOf() - dayjs(a.occurred_at).valueOf());
    }, [violationsResult?.data]);

    const columns: ColumnsType<ViolationResponse> = [
        {
            title: 'Loại',
            dataIndex: 'entry_type',
            key: 'entry_type',
            width: 130,
            render: (type: string) => (
                <Tag color={getViolationEntryTypeColor(type)}>
                    {getViolationEntryTypeLabel(type)}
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
        { title: 'Lý do', dataIndex: 'reason', key: 'reason', ellipsis: true },
        {
            title: 'Thời gian',
            dataIndex: 'occurred_at',
            key: 'occurred_at',
            width: 140,
            render: (d: string) => dayjs(d).format('DD/MM/YYYY HH:mm'),
        },
    ];

    return (
        <>
            <MonthFilterBar selectedDate={selectedDate} onChange={setSelectedDate} />
            {balance && (
                <div className="mb-4 flex flex-wrap gap-3">
                    <Tag color="red">Vi phạm hiệu lực: {balance.active_violation_count}</Tag>
                    <Tag color="orange">Đã ghi nhận: {balance.total_charges}</Tag>
                    <Tag color="green">Đã gỡ phạt: {balance.total_waivers}</Tag>
                </div>
            )}
            <Table
                dataSource={sortedViolations}
                columns={columns}
                rowKey="id"
                loading={isLoading}
                pagination={{ pageSize: 10 }}
                scroll={{ x: 600 }}
                onRow={(record) => ({
                    onClick: () => setSelectedViolation(record),
                    className: 'cursor-pointer hover:bg-gray-50'
                })}
            />

            <Modal
                title={<><WarningOutlined className="text-red-500 mr-2" /> Chi tiết vi phạm</>}
                open={!!selectedViolation}
                onCancel={() => setSelectedViolation(null)}
                footer={null}
            >
                {selectedViolation && (
                    <Descriptions column={1} bordered size="small">
                        <Descriptions.Item label="Loại">
                            <Tag color={getViolationEntryTypeColor(selectedViolation.entry_type)}>
                                {getViolationEntryTypeLabel(selectedViolation.entry_type)}
                            </Tag>
                        </Descriptions.Item>
                        <Descriptions.Item label="Trọng số">{selectedViolation.weight_delta}</Descriptions.Item>
                        <Descriptions.Item label="Lý do">{selectedViolation.reason}</Descriptions.Item>
                        <Descriptions.Item label="Thời gian">
                            {dayjs(selectedViolation.occurred_at).format('DD/MM/YYYY HH:mm')}
                        </Descriptions.Item>
                        <Descriptions.Item label="Tham chiếu">
                            {selectedViolation.reference_entry_id ?? '--'}
                        </Descriptions.Item>
                        <Descriptions.Item label="Nguồn">
                            {selectedViolation.source_type} {selectedViolation.source_id ?? ''}
                        </Descriptions.Item>
                    </Descriptions>
                )}
            </Modal>
        </>
    );
};

export default ProfileViolationsTab;
