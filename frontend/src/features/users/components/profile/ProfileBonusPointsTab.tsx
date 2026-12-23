import React, { useMemo, useState } from 'react';
import { Table, Tag, Modal, Descriptions } from 'antd';
import { TrophyOutlined } from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import dayjs from 'dayjs';
import type { Dayjs } from 'dayjs';
import { useBonusPoints, useBonusBalance } from '@/features/activity';
import type { BonusPointResponse } from '@/features/activity/types/activity.types';
import MonthFilterBar from './MonthFilterBar';

interface ProfileBonusPointsTabProps {
    userId: number;
    isActive: boolean;
}

export const ProfileBonusPointsTab: React.FC<ProfileBonusPointsTabProps> = ({
    userId,
    isActive
}) => {
    const [selectedDate, setSelectedDate] = useState<Dayjs | null>(null);
    const [selectedBonus, setSelectedBonus] = useState<BonusPointResponse | null>(null);

    const { data: bonusPoints = [], isLoading } = useBonusPoints({
        userId,
        month: selectedDate ? selectedDate.month() + 1 : undefined,
        year: selectedDate ? selectedDate.year() : undefined,
        enabled: isActive && !!userId,
    });

    const { data: balance } = useBonusBalance(userId, isActive && !!userId);

    const sortedBonusPoints = useMemo(
        () => [...bonusPoints].sort((a, b) => dayjs(b.occurred_at).valueOf() - dayjs(a.occurred_at).valueOf()),
        [bonusPoints]
    );

    const columns: ColumnsType<BonusPointResponse> = [
        {
            title: 'Loại',
            dataIndex: 'entry_type',
            key: 'entry_type',
            width: 100,
            render: (type: string) => (
                <Tag color={type === 'REVERSAL' ? 'red' : 'green'}>{type}</Tag>
            ),
        },
        {
            title: 'Hoạt động',
            dataIndex: 'activity_type',
            key: 'activity_type',
            width: 140,
            render: (activityType: string) => (
                <Tag color="blue">{activityType || 'OTHER'}</Tag>
            ),
        },
        { title: 'Lý do', dataIndex: 'reason', key: 'reason', ellipsis: true },
        {
            title: 'Điểm',
            dataIndex: 'points',
            key: 'points',
            width: 80,
            render: (val: number, record: BonusPointResponse) => (
                <Tag color={record.entry_type === 'REVERSAL' ? 'red' : 'green'}>
                    {record.entry_type === 'REVERSAL' ? `-${val}` : `+${val}`}
                </Tag>
            ),
        },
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
                    <Tag color="green">Điểm cộng hiệu lực: {balance.net_points}</Tag>
                </div>
            )}
            <Table
                dataSource={sortedBonusPoints}
                columns={columns}
                rowKey="id"
                loading={isLoading}
                pagination={{ pageSize: 10 }}
                scroll={{ x: 600 }}
                onRow={(record) => ({
                    onClick: () => setSelectedBonus(record),
                    className: 'cursor-pointer hover:bg-gray-50'
                })}
            />

            <Modal
                title={<><TrophyOutlined className="text-green-500 mr-2" /> Chi tiết điểm cộng</>}
                open={!!selectedBonus}
                onCancel={() => setSelectedBonus(null)}
                footer={null}
            >
                {selectedBonus && (
                    <Descriptions column={1} bordered size="small">
                        <Descriptions.Item label="Loại">
                            <Tag color={selectedBonus.entry_type === 'REVERSAL' ? 'red' : 'green'}>
                                {selectedBonus.entry_type}
                            </Tag>
                        </Descriptions.Item>
                        <Descriptions.Item label="Hoạt động">{selectedBonus.activity_type}</Descriptions.Item>
                        <Descriptions.Item label="Lý do">{selectedBonus.reason}</Descriptions.Item>
                        <Descriptions.Item label="Điểm cộng">
                            <Tag color={selectedBonus.entry_type === 'REVERSAL' ? 'red' : 'green'}>
                                {selectedBonus.entry_type === 'REVERSAL' ? `-${selectedBonus.points}` : `+${selectedBonus.points}`}
                            </Tag>
                        </Descriptions.Item>
                        <Descriptions.Item label="Thời gian">
                            {dayjs(selectedBonus.occurred_at).format('DD/MM/YYYY HH:mm')}
                        </Descriptions.Item>
                        <Descriptions.Item label="Tham chiếu">
                            {selectedBonus.reference_entry_id ?? '--'}
                        </Descriptions.Item>
                    </Descriptions>
                )}
            </Modal>
        </>
    );
};

export default ProfileBonusPointsTab;
