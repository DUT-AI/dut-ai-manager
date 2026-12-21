import { useState, useMemo } from 'react';
import {
    Button,
    Card,
    Space,
    Table,
    Tag,
    Avatar,
    Typography,
    Grid,
    Modal,
    Input,
    DatePicker,
    Select,
    Segmented,
    message,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import {
    PlusOutlined,
    TrophyOutlined,
    UserOutlined,
    UndoOutlined,
    CalendarOutlined,
    ClockCircleOutlined,
    CheckCircleOutlined,
    AuditOutlined,
    BarChartOutlined,
    UnorderedListOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type { Dayjs } from 'dayjs';
import { motion, type Variants } from 'motion/react';
import { useAuth } from '@/features/auth';
import { BonusPointPermission } from '@/features/rbac/types/rbac.types';
import {
    useBonusPoints,
    useCreateBonusPoint,
    useReverseBonusPoint,
    useBonusBalance,
} from '@/features/activity';
import { useUserOptions } from '@/features/users';
import { useTablePagination } from '@/hooks';
import { LedgerSummaryView } from '@/features/academic-report';
import { BonusPointModal } from '@/features/users/components/BonusPointModal';
import type {
    BonusAwardStatus,
    BonusPointCreate,
    BonusPointResponse,
} from '@/features/activity/types/activity.types';
import {
    getBonusEntryTypeColor,
    getBonusEntryTypeLabel,
} from '../constants/bonusPointLabels';

const { Title, Text } = Typography;
const { Option } = Select;
const { TextArea } = Input;

type BonusViewMode = 'awards' | 'ledger' | 'summary';

const containerVariants: Variants = {
    hidden: { opacity: 0 },
    visible: {
        opacity: 1,
        transition: {
            staggerChildren: 0.08,
        },
    },
};

const itemVariants: Variants = {
    hidden: { opacity: 0, y: 16 },
    visible: {
        opacity: 1,
        y: 0,
        transition: { duration: 0.35, ease: 'easeOut' },
    },
};

const getErrorMessage = (error: unknown, fallback: string): string => {
    if (typeof error === 'object' && error !== null && 'response' in error) {
        const res = (error as { response?: { data?: { message?: unknown } } }).response;
        if (typeof res?.data?.message === 'string' && res.data.message) {
            return res.data.message;
        }
    }
    return fallback;
};

export const BonusPointManagementPage = () => {
    const { hasPermission } = useAuth();
    const screens = Grid.useBreakpoint();
    const { page, pageSize, resetPage, getPaginationProps } = useTablePagination();

    const [viewMode, setViewMode] = useState<BonusViewMode>('awards');
    const [filterUserId, setFilterUserId] = useState<number | undefined>(undefined);
    const [filterStatus, setFilterStatus] = useState<BonusAwardStatus | undefined>(undefined);
    const [filterEntryType, setFilterEntryType] = useState<'AWARD' | 'REVERSAL' | undefined>(undefined);
    const [filterDate, setFilterDate] = useState<Dayjs | null>(null);

    const isSummary = viewMode === 'summary';
    const isLedgerMode = viewMode === 'ledger';

    const handleViewModeChange = (mode: BonusViewMode) => {
        setViewMode(mode);
        resetPage();
    };

    const { data: bonusPointsData, isLoading } = useBonusPoints({
        userId: filterUserId,
        entryType: viewMode === 'awards' ? 'AWARD' : filterEntryType,
        status: viewMode === 'awards' ? filterStatus : undefined,
        month: filterDate ? filterDate.month() + 1 : undefined,
        year: filterDate ? filterDate.year() : undefined,
        page,
        pageSize,
        enabled: !isSummary,
    });
    const bonusPoints = useMemo(() => bonusPointsData ?? [], [bonusPointsData]);
    const { data: users = [] } = useUserOptions();
    const userNameById = useMemo(() => {
        const map: Record<number, string> = {};
        users.forEach((user) => {
            map[user.id] = user.name;
        });
        return map;
    }, [users]);

    const { data: balance } = useBonusBalance(filterUserId, !!filterUserId && !isSummary);

    const createBonusPoint = useCreateBonusPoint();
    const reverseBonusPoint = useReverseBonusPoint();

    const [isModalOpen, setIsModalOpen] = useState(false);
    const [reverseItem, setReverseItem] = useState<BonusPointResponse | null>(null);
    const [reverseReason, setReverseReason] = useState('');
    const [reverseLoading, setReverseLoading] = useState(false);

    const canCreate = hasPermission(BonusPointPermission.CREATE);
    const canUpdate = hasPermission(BonusPointPermission.UPDATE);

    const handleCreate = async (values: BonusPointCreate) => {
        try {
            await createBonusPoint.mutateAsync(values);
            message.success('Thêm điểm cộng thành công');
            setIsModalOpen(false);
        } catch (error: unknown) {
            message.error(getErrorMessage(error, 'Thao tác thất bại'));
        }
    };

    const handleOpenReverse = (item: BonusPointResponse) => {
        setReverseItem(item);
        setReverseReason('');
    };

    const handleConfirmReverse = async () => {
        if (!reverseItem) return;
        const trimmed = reverseReason.trim();
        if (!trimmed) {
            message.warning('Vui lòng nhập lý do hoàn tác');
            return;
        }
        try {
            setReverseLoading(true);
            await reverseBonusPoint.mutateAsync({
                entryId: reverseItem.id,
                data: { reason: trimmed },
            });
            message.success('Hoàn tác điểm cộng thành công');
            setReverseItem(null);
            setReverseReason('');
        } catch (error: unknown) {
            message.error(getErrorMessage(error, 'Hoàn tác thất bại'));
        } finally {
            setReverseLoading(false);
        }
    };

    const hasActiveFilter = Boolean(
        filterUserId !== undefined ||
        filterDate !== null ||
        (viewMode === 'awards' ? filterStatus !== undefined : filterEntryType !== undefined)
    );

    const renderActivityTag = (activityType: string) => {
        const isClub = activityType === 'CLUB_ACTIVITY';
        return (
            <Tag
                color={isClub ? 'blue' : 'purple'}
                className="px-2.5 py-0.5 rounded-md text-xs font-medium inline-flex items-center gap-1.5"
            >
                {isClub ? <ClockCircleOutlined /> : <TrophyOutlined />}
                {isClub ? 'Hoạt động CLB' : 'Điểm cộng khác'}
            </Tag>
        );
    };

    const ledgerColumns: ColumnsType<BonusPointResponse> = [
        {
            title: 'Thành viên',
            key: 'user',
            width: 220,
            render: (_, record) => (
                <Space>
                    <Avatar
                        src={record.user?.avatar_url || undefined}
                        icon={<UserOutlined />}
                        size="small"
                        className="bg-linear-to-br from-emerald-500 to-teal-500 shadow-sm"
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
                <Tag color={getBonusEntryTypeColor(entryType)}>
                    {getBonusEntryTypeLabel(entryType)}
                </Tag>
            ),
        },
        {
            title: 'Hoạt động',
            dataIndex: 'activity_type',
            key: 'activity_type',
            width: 165,
            render: (activityType: string) => renderActivityTag(activityType),
        },
        {
            title: 'Biến động',
            dataIndex: 'points',
            key: 'points',
            width: 110,
            render: (points: number, record) => {
                const isReversal = record.entry_type === 'REVERSAL';
                return (
                    <Text strong type={isReversal ? 'danger' : 'success'}>
                        {isReversal ? `${points < 0 ? points : -points}` : `+${points}`} điểm
                    </Text>
                );
            },
        },
        {
            title: 'Lý do',
            dataIndex: 'reason',
            key: 'reason',
            render: (reason: string, record) => (
                <div className="py-1">
                    <Text className="block whitespace-pre-wrap break-words text-gray-700 leading-relaxed font-normal">
                        {reason || 'Không có lý do cụ thể'}
                    </Text>
                    {record.reference_entry_id && (
                        <Text type="secondary" className="text-xs">
                            Đối ứng cho điểm cộng #{record.reference_entry_id}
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
    ];

    const awardColumns: ColumnsType<BonusPointResponse> = [
        {
            title: 'Thành viên',
            key: 'user',
            width: 220,
            render: (_, record) => (
                <Space>
                    <Avatar
                        src={record.user?.avatar_url || undefined}
                        icon={<UserOutlined />}
                        size="small"
                        className={
                            record.is_reversed
                                ? 'bg-gray-300 shadow-xs'
                                : 'bg-linear-to-br from-emerald-500 to-teal-500 shadow-sm'
                        }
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
            render: (_, record) =>
                record.is_reversed ? (
                    <Tag color="default">Đã hoàn tác</Tag>
                ) : (
                    <Tag color="green" icon={<CheckCircleOutlined />}>
                        Đang hiệu lực
                    </Tag>
                ),
        },
        {
            title: 'Hoạt động',
            dataIndex: 'activity_type',
            key: 'activity_type',
            width: 165,
            render: (activityType: string) => renderActivityTag(activityType),
        },
        {
            title: 'Điểm',
            dataIndex: 'points',
            key: 'points',
            width: 105,
            render: (points: number, record) => (
                <Tag
                    color={record.is_reversed ? 'default' : 'success'}
                    className={`font-semibold text-sm px-2 py-0.5 rounded-md ${
                        record.is_reversed ? 'line-through text-gray-400' : ''
                    }`}
                >
                    +{points} điểm
                </Tag>
            ),
            sorter: (a, b) => a.points - b.points,
        },
        {
            title: 'Lý do cộng điểm',
            dataIndex: 'reason',
            key: 'reason',
            render: (reason: string, record) => (
                <div className="py-1 space-y-1">
                    <Text
                        className={`block whitespace-pre-wrap break-words leading-relaxed font-normal ${
                            record.is_reversed ? 'text-gray-400 line-through' : 'text-gray-700'
                        }`}
                    >
                        {reason || 'Không có lý do cụ thể'}
                    </Text>
                    {record.is_reversed && (
                        <Text type="warning" className="block text-xs">
                            Đã hoàn tác{record.reversal_reason ? `: ${record.reversal_reason}` : ''}
                            {record.reversed_at ? ` (${dayjs(record.reversed_at).format('DD/MM/YYYY HH:mm')})` : ''}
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
            sorter: (a, b) => dayjs(a.occurred_at).valueOf() - dayjs(b.occurred_at).valueOf(),
        },
        {
            title: 'Thao tác',
            key: 'actions',
            width: 120,
            align: 'center' as const,
            render: (_: unknown, record: BonusPointResponse) =>
                record.entry_type === 'AWARD' && !record.is_reversed ? (
                    <Button
                        icon={<UndoOutlined />}
                        size="small"
                        onClick={() => handleOpenReverse(record)}
                        disabled={!canUpdate}
                    >
                        Hoàn tác
                    </Button>
                ) : (
                    <Text type="secondary" className="text-xs">--</Text>
                ),
        },
    ];

    return (
        <motion.div
            variants={containerVariants}
            initial="hidden"
            animate="visible"
            className="p-4 md:p-6"
        >
            <Card
                className={!screens.md ? 'bg-transparent shadow-none border-none' : 'shadow-sm border-gray-100 rounded-xl overflow-hidden'}
                styles={{ body: { padding: !screens.md ? 0 : undefined } }}
            >
                <motion.div variants={itemVariants} className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-6 px-3 md:px-0">
                    <Space size="middle">
                        <div className="hidden md:flex w-12 h-12 rounded-xl bg-emerald-50 items-center justify-center text-emerald-600 shadow-sm">
                            <TrophyOutlined className="text-2xl" />
                        </div>
                        <div>
                            <Title level={3} className="text-xl md:text-2xl mt-4 text-emerald-700">Quản lý Điểm cộng</Title>
                            <Text type="secondary" className="text-xs md:text-sm">Theo dõi điểm cộng và hoàn tác cho thành viên</Text>
                        </div>
                    </Space>
                    {canCreate && (
                        <Button
                            type="primary"
                            icon={<PlusOutlined />}
                            onClick={() => setIsModalOpen(true)}
                            className="w-full md:w-auto bg-linear-to-r from-emerald-600 to-teal-600 border-none shadow-md h-10 px-6 font-semibold"
                        >
                            Thêm Điểm cộng
                        </Button>
                    )}
                </motion.div>

                {!isSummary && (
                    <motion.div variants={itemVariants} className="flex flex-wrap items-center gap-4 mb-6 mx-3 md:mx-0 bg-gray-50/50 p-4 rounded-lg border border-gray-100">
                        <div className="flex flex-col gap-1.5 min-w-[200px] w-full md:w-auto">
                            <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1.5">
                                <UserOutlined className="text-emerald-500" /> Lọc theo thành viên
                            </span>
                            <Select
                                allowClear
                                showSearch
                                placeholder="Tất cả thành viên"
                                className="w-full"
                                value={filterUserId}
                                onChange={(val) => {
                                    setFilterUserId(val);
                                    resetPage();
                                }}
                                optionFilterProp="children"
                                filterOption={(input, option) =>
                                    String(option?.children ?? '').toLowerCase().includes(input.toLowerCase())
                                }
                            >
                                {users.map((u) => (
                                    <Option key={u.id} value={u.id}>
                                        {u.name}
                                    </Option>
                                ))}
                            </Select>
                        </div>

                        <div className="flex flex-col gap-1.5 min-w-[160px] w-full md:w-auto">
                            <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1.5">
                                <CalendarOutlined className="text-emerald-500" /> Lọc theo tháng/năm
                            </span>
                            <DatePicker
                                picker="month"
                                placeholder="Tất cả thời gian"
                                className="w-full"
                                value={filterDate}
                                onChange={(val) => {
                                    setFilterDate(val);
                                    resetPage();
                                }}
                                format="MM/YYYY"
                            />
                        </div>

                        {viewMode === 'awards' ? (
                            <div className="flex flex-col gap-1.5 min-w-[170px] w-full md:w-auto">
                                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1.5">
                                    <CheckCircleOutlined className="text-emerald-500" /> Trạng thái
                                </span>
                                <Select
                                    allowClear
                                    placeholder="Tất cả trạng thái"
                                    className="w-full"
                                    value={filterStatus}
                                    onChange={(val) => {
                                        setFilterStatus(val);
                                        resetPage();
                                    }}
                                >
                                    <Option value="ACTIVE">Đang hiệu lực</Option>
                                    <Option value="REVERSED">Đã hoàn tác</Option>
                                </Select>
                            </div>
                        ) : (
                            <div className="flex flex-col gap-1.5 min-w-[170px] w-full md:w-auto">
                                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1.5">
                                    <TrophyOutlined className="text-emerald-500" /> Loại ghi nhận
                                </span>
                                <Select
                                    allowClear
                                    placeholder="Tất cả loại"
                                    className="w-full"
                                    value={filterEntryType}
                                    onChange={(val) => {
                                        setFilterEntryType(val);
                                        resetPage();
                                    }}
                                >
                                    <Option value="AWARD">Cộng điểm (+)</Option>
                                    <Option value="REVERSAL">Hoàn tác (-)</Option>
                                </Select>
                            </div>
                        )}

                        {hasActiveFilter && (
                            <Button
                                type="link"
                                onClick={() => {
                                    setFilterUserId(undefined);
                                    setFilterStatus(undefined);
                                    setFilterEntryType(undefined);
                                    setFilterDate(null);
                                    resetPage();
                                }}
                                className="md:self-end h-10 px-2 text-emerald-600"
                            >
                                Xóa bộ lọc
                            </Button>
                        )}
                    </motion.div>
                )}

                <motion.div variants={itemVariants} className="mb-4 px-3 md:px-0 flex flex-wrap items-center justify-between gap-2">
                    <Segmented<BonusViewMode>
                        value={viewMode}
                        onChange={(val) => handleViewModeChange(val)}
                        options={[
                            {
                                label: (
                                    <Space size={6}>
                                        <UnorderedListOutlined />
                                        <span>Danh sách điểm cộng</span>
                                    </Space>
                                ),
                                value: 'awards',
                            },
                            {
                                label: (
                                    <Space size={6}>
                                        <AuditOutlined />
                                        <span>Lịch sử đối soát</span>
                                    </Space>
                                ),
                                value: 'ledger',
                            },
                            {
                                label: (
                                    <Space size={6}>
                                        <BarChartOutlined />
                                        <span>Tổng hợp</span>
                                    </Space>
                                ),
                                value: 'summary',
                            },
                        ]}
                    />
                </motion.div>

                {isSummary ? (
                    <LedgerSummaryView type="bonus" />
                ) : (
                    <>
                        {balance && filterUserId && (
                            <motion.div variants={itemVariants} className="mb-4 mx-3 md:mx-0 flex flex-wrap gap-2">
                                <Tag color="green">Điểm cộng hiệu lực: {balance.net_points}</Tag>
                            </motion.div>
                        )}

                        <motion.div variants={itemVariants}>
                            <Table
                                columns={isLedgerMode ? ledgerColumns : awardColumns}
                                dataSource={bonusPoints}
                                rowKey="id"
                                loading={isLoading}
                                pagination={getPaginationProps(bonusPointsData?.pagination?.total)}
                                className="border border-gray-100 rounded-lg custom-table"
                                locale={{ emptyText: 'Chưa có ghi nhận điểm cộng nào' }}
                            />
                        </motion.div>
                    </>
                )}
            </Card>

            {isModalOpen && (
                <BonusPointModal
                    open={isModalOpen}
                    initialDate={dayjs()}
                    onSubmit={handleCreate}
                    onCancel={() => setIsModalOpen(false)}
                />
            )}

            <Modal
                title="Hoàn tác điểm cộng"
                open={reverseItem !== null}
                onCancel={() => {
                    setReverseItem(null);
                    setReverseReason('');
                }}
                onOk={handleConfirmReverse}
                confirmLoading={reverseLoading}
                okText="Hoàn tác"
                cancelText="Hủy"
                destroyOnClose
            >
                {reverseItem && (
                    <div className="mb-3 text-sm text-gray-600">
                        Điểm cộng #{reverseItem.id} của {reverseItem.user?.name || userNameById[reverseItem.user_id] || `User #${reverseItem.user_id}`}
                    </div>
                )}
                <TextArea
                    rows={3}
                    value={reverseReason}
                    onChange={(e) => setReverseReason(e.target.value)}
                    placeholder="Nhập lý do hoàn tác"
                />
            </Modal>
        </motion.div>
    );
};

export default BonusPointManagementPage;
