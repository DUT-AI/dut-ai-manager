import { useState } from 'react';
import {
    Avatar,
    Card,
    DatePicker,
    Grid,
    Input,
    List,
    Space,
    Table,
    Tag,
    Typography,
} from 'antd';
import {
    SearchOutlined,
    UserOutlined,
    EyeOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type { ColumnsType } from 'antd/es/table';
import type { ReportItem, UserSummaryDto } from '@/features/academic-report/types/report.types';
import { useDebounce } from '@/hooks/useDebounce';
import { useAcademicReport } from '@/features/academic-report/hooks/useAcademicReport';
import { UserRecordDetailModal } from '../../users/components/UserRecordDetailModal';

const { Text } = Typography;
const { useBreakpoint } = Grid;
const { RangePicker } = DatePicker;

export interface LedgerSummaryViewProps {
    type: 'bonus' | 'violation';
}

const RankBadge = ({ rank }: { rank: number }) => {
    if (rank === 1) return <Tag color="gold" className="text-base px-2 py-0.5 m-0">#1 🏆</Tag>;
    if (rank === 2) return <Tag color="geekblue" className="text-base px-2 py-0.5 m-0">#2 🥈</Tag>;
    if (rank === 3) return <Tag color="cyan" className="text-base px-2 py-0.5 m-0">#3 🥉</Tag>;
    return <span className="text-gray-500 font-semibold text-lg">#{rank}</span>;
};

interface MobileListViewProps {
    data: ReportItem[];
    loading: boolean;
    type: 'bonus' | 'violation';
    onSelectUser: (item: ReportItem) => void;
}

const MobileListView = ({ data, loading, type, onSelectUser }: MobileListViewProps) => (
    <div className="mt-4 px-3">
        <List
            dataSource={data}
            loading={loading}
            split={false}
            renderItem={(item) => (
                <List.Item className="px-2 !border-0">
                    <Card
                        hoverable
                        onClick={() => onSelectUser(item)}
                        className="w-full shadow-sm border-gray-100 overflow-hidden cursor-pointer transition-shadow hover:shadow-md"
                        styles={{ body: { padding: '16px' } }}
                    >
                        <div className="flex items-center justify-between mb-4">
                            <RankBadge rank={item.rank} />
                            <Tag className="m-0 cursor-pointer">{item.details_count} records <EyeOutlined className="ml-1" /></Tag>
                        </div>
                        <div className="flex items-center gap-3 mb-5">
                            <Avatar size={48} src={item.user?.avatar_url} icon={<UserOutlined />} className="shrink-0" />
                            <div className="flex flex-col min-w-0 flex-1">
                                <Text strong className="truncate text-base">{item.user?.name || 'Unknown'}</Text>
                                <Text type="secondary" className="text-xs truncate">{item.user?.email}</Text>
                            </div>
                        </div>
                        <div className="flex justify-between items-center pt-3 border-t border-gray-50 bg-gray-50 -mx-4 -mb-4 px-4 py-3">
                            <Text type="secondary" className="text-sm">Total {type === 'bonus' ? 'Points' : 'Violations'}</Text>
                            <Text strong className="text-xl leading-none" type={type === 'bonus' ? 'success' : 'danger'}>
                                {type === 'bonus' ? `+${item.total_points}` : item.total_violations}
                            </Text>
                        </div>
                    </Card>
                </List.Item>
            )}
        />
    </div>
);

interface DesktopTableViewProps {
    columns: ColumnsType<ReportItem>;
    data: ReportItem[];
    loading: boolean;
    onSelectUser: (item: ReportItem) => void;
}

const DesktopTableView = ({ columns, data, loading, onSelectUser }: DesktopTableViewProps) => (
    <Table
        columns={columns}
        dataSource={data}
        rowKey={(record) => record.user?.id || Math.random()}
        loading={loading}
        pagination={{
            defaultPageSize: 20,
            pageSizeOptions: ['10', '20', '50', '100'],
            showSizeChanger: true,
            showTotal: (total, range) => `${range[0]}-${range[1]} của ${total} học viên`,
        }}
        className="p-4 cursor-pointer"
        onRow={(record) => ({
            onClick: () => onSelectUser(record),
            className: "hover:bg-indigo-50/40 transition-colors"
        })}
    />
);

/**
 * Bảng xếp hạng tổng hợp (tổng điểm / số record theo thành viên) dùng chung cho
 * trang Quản lý Điểm cộng và Quản lý Vi phạm (sub-view "Tổng hợp").
 * Chỉ render toolbar lọc + bảng/list xếp hạng + modal chi tiết; header của trang
 * do page chứa nó đảm nhiệm.
 */
export const LedgerSummaryView = ({ type }: LedgerSummaryViewProps) => {
    // Filters
    const [dateRange, setDateRange] = useState<[dayjs.Dayjs | null, dayjs.Dayjs | null] | null>(null);
    const [searchText, setSearchText] = useState('');
    const debouncedSearchText = useDebounce(searchText, 500);

    // Detail Modal State
    const [selectedUser, setSelectedUser] = useState<UserSummaryDto | null>(null);
    const [selectedUserTotal, setSelectedUserTotal] = useState<number>(0);
    const [isModalOpen, setIsModalOpen] = useState(false);

    const startDateStr = dateRange?.[0] ? dateRange[0].format('YYYY-MM-DD') : undefined;
    const endDateStr = dateRange?.[1] ? dateRange[1].format('YYYY-MM-DD') : undefined;
    const detailMonth =
        dateRange?.[0] && dateRange?.[1] &&
        dateRange[0].month() === dateRange[1].month() &&
        dateRange[0].year() === dateRange[1].year()
            ? dateRange[0].month() + 1
            : undefined;
    const detailYear =
        dateRange?.[0] && dateRange?.[1] &&
        dateRange[0].month() === dateRange[1].month() &&
        dateRange[0].year() === dateRange[1].year()
            ? dateRange[0].year()
            : undefined;

    // Use query hook
    const { data: reportData, isLoading } = useAcademicReport({
        type,
        startDate: startDateStr,
        endDate: endDateStr,
        keyword: debouncedSearchText,
    });

    const data = reportData?.items || [];

    const handleSelectUser = (item: ReportItem) => {
        if (!item.user) return;
        setSelectedUser(item.user);
        setSelectedUserTotal(type === 'bonus' ? (item.total_points || 0) : (item.total_violations || 0));
        setIsModalOpen(true);
    };

    const columns: ColumnsType<ReportItem> = [
        {
            title: 'Rank',
            dataIndex: 'rank',
            key: 'rank',
            width: 80,
            render: (rank: number) => <RankBadge rank={rank} />
        },
        {
            title: 'Member',
            dataIndex: 'user',
            key: 'user',
            render: (user: ReportItem['user']) => (
                <Space>
                    <Avatar src={user?.avatar_url} icon={<UserOutlined />} />
                    <div className="flex flex-col">
                        <Text strong className="hover:text-indigo-600">{user?.name || 'Unknown'}</Text>
                        <Text type="secondary" className="text-xs">{user?.email}</Text>
                    </div>
                </Space>
            )
        },
        {
            title: type === 'bonus' ? 'Total Points' : 'Total Violations',
            key: 'total',
            render: (_: unknown, record: ReportItem) => (
                <Text strong className="text-lg" type={type === 'bonus' ? 'success' : 'danger'}>
                    {type === 'bonus' ? `+${record.total_points}` : record.total_violations}
                </Text>
            ),
            sorter: (a: ReportItem, b: ReportItem) => {
                return type === 'bonus'
                    ? ((a.total_points ?? 0) - (b.total_points ?? 0))
                    : ((a.total_violations ?? 0) - (b.total_violations ?? 0));
            },
            defaultSortOrder: 'descend' as const,
        },
        {
            title: 'Record Count',
            dataIndex: 'details_count',
            key: 'count',
            render: (count: number) => (
                <Tag color="blue" className="cursor-pointer">
                    <Space size="small">
                        <span>{count} records</span>
                        <EyeOutlined />
                    </Space>
                </Tag>
            )
        }
    ];

    const screens = useBreakpoint();

    return (
        <div>
            <div className="mb-6 p-4 bg-gray-50/70 dark:bg-gray-800/40 rounded-xl border border-gray-100 dark:border-gray-800 flex flex-wrap gap-4 items-center">
                <div className="w-full sm:w-64">
                    <RangePicker
                        allowClear
                        value={dateRange}
                        onChange={(dates) => setDateRange(dates)}
                        format="DD/MM/YYYY"
                        placeholder={['Từ ngày', 'Đến ngày']}
                        className="w-full"
                    />
                </div>
                <div className="w-full sm:w-64">
                    <Input
                        prefix={<SearchOutlined className="text-gray-400" />}
                        placeholder="Search member..."
                        value={searchText}
                        onChange={e => setSearchText(e.target.value)}
                        allowClear
                        className="w-full"
                    />
                </div>
            </div>

            {screens.md ? (
                <DesktopTableView columns={columns} data={data} loading={isLoading} onSelectUser={handleSelectUser} />
            ) : (
                <MobileListView data={data} loading={isLoading} type={type} onSelectUser={handleSelectUser} />
            )}

            {/* Modal xem chi tiết các record của user */}
            <UserRecordDetailModal
                isOpen={isModalOpen}
                onClose={() => setIsModalOpen(false)}
                user={selectedUser}
                type={type}
                totalValue={selectedUserTotal}
                month={detailMonth}
                year={detailYear}
                isMobile={!screens.md}
            />
        </div>
    );
};

export default LedgerSummaryView;
