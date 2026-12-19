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
    message,
    Tooltip,
} from 'antd';
import type { ColumnsType } from 'antd/es/table';
import {
    PlusOutlined,
    TrophyOutlined,
    UserOutlined,
    UndoOutlined,
    CalendarOutlined,
    ClockCircleOutlined,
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
import { BonusPointModal } from '@/features/users/components/BonusPointModal';
import type { BonusPointCreate, BonusPointResponse } from '@/features/activity/types/activity.types';

const { Title, Text } = Typography;
const { Option } = Select;
const { TextArea } = Input;

const containerVariants: Variants = {
    hidden: { opacity: 0 },
    visible: {
        opacity: 1,
        transition: {
            staggerChildren: 0.1,
        },
    },
};

const itemVariants: Variants = {
    hidden: { opacity: 0, y: 20 },
    visible: {
        opacity: 1,
        y: 0,
        transition: { duration: 0.4, ease: 'easeOut' },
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

    const [filterUserId, setFilterUserId] = useState<number | undefined>(undefined);
    const [filterEntryType, setFilterEntryType] = useState<'AWARD' | 'REVERSAL' | undefined>(undefined);
    const [filterDate, setFilterDate] = useState<Dayjs | null>(null);

    const { data: bonusPointsData, isLoading } = useBonusPoints({
        userId: filterUserId,
        entryType: filterEntryType,
        month: filterDate ? filterDate.month() + 1 : undefined,
        year: filterDate ? filterDate.year() : undefined,
        page,
        pageSize,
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

    const { data: balance } = useBonusBalance(filterUserId, !!filterUserId);

    const createBonusPoint = useCreateBonusPoint();
    const reverseBonusPoint = useReverseBonusPoint();

    const [isModalOpen, setIsModalOpen] = useState(false);
    const [reverseItem, setReverseItem] = useState<BonusPointResponse | null>(null);
    const [reverseReason, setReverseReason] = useState('');
    const [reverseLoading, setReverseLoading] = useState(false);

    const canCreate = hasPermission(BonusPointPermission.CREATE);
    const canUpdate = hasPermission(BonusPointPermission.UPDATE);

    const stats = useMemo(() => {
        let awardedPoints = 0;
        let reversedPoints = 0;
        let awardCount = 0;
        let reversalCount = 0;

        bonusPoints.forEach((item) => {
            const pts = item.points || 0;
            if (item.entry_type === 'AWARD') {
                awardedPoints += pts;
                awardCount += 1;
            } else {
                reversedPoints += pts;
                reversalCount += 1;
            }
        });

        return {
            awardedPoints,
            reversedPoints,
            netPoints: awardedPoints - reversedPoints,
            awardCount,
            reversalCount,
            totalCount: bonusPoints.length,
        };
    }, [bonusPoints]);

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

    const columns: ColumnsType<BonusPointResponse> = [
        {
            title: 'Thành viên',
            key: 'user',
            width: 220,
            render: (_, record) => (
                <div className="flex items-center gap-3">
                    <Avatar icon={<UserOutlined />} size="default" className="bg-emerald-500" />
                    <div>
                        <Text strong className="block text-gray-800 dark:text-gray-200">
                            {userNameById[record.user_id] || `User #${record.user_id}`}
                        </Text>
                        <Text type="secondary" className="text-xs">ID: {record.user_id}</Text>
                    </div>
                </div>
            ),
        },
        {
            title: 'Loại',
            dataIndex: 'entry_type',
            key: 'entry_type',
            width: 110,
            render: (entryType: string) => (
                <Tag color={entryType === 'REVERSAL' ? 'red' : 'green'}>{entryType}</Tag>
            ),
        },
        {
            title: 'Hoạt động',
            dataIndex: 'activity_type',
            key: 'activity_type',
            width: 170,
            render: (activityType: string) => {
                const isClub = activityType === 'CLUB_ACTIVITY';
                return (
                    <Tag color={isClub ? 'blue' : 'purple'} className="px-2.5 py-1 rounded-md text-xs font-medium inline-flex items-center gap-1.5">
                        {isClub ? <ClockCircleOutlined /> : <TrophyOutlined />}
                        {isClub ? 'Hoạt động CLB' : 'Điểm cộng khác'}
                    </Tag>
                );
            },
        },
        {
            title: 'Điểm',
            dataIndex: 'points',
            key: 'points',
            width: 100,
            render: (points: number, record) => (
                <Tag color={record.entry_type === 'REVERSAL' ? 'red' : 'success'} className="font-semibold text-sm px-2 py-0.5 rounded-md">
                    {record.entry_type === 'REVERSAL' ? `-${points}` : `+${points}`} điểm
                </Tag>
            ),
            sorter: (a, b) => a.points - b.points,
        },
        {
            title: 'Lý do ghi nhận',
            dataIndex: 'reason',
            key: 'reason',
            render: (reason: string) => (
                <Text className="text-gray-700 dark:text-gray-300 font-medium">
                    {reason || 'Không có lý do cụ thể'}
                </Text>
            ),
        },
        {
            title: 'Thời gian',
            dataIndex: 'occurred_at',
            key: 'occurred_at',
            width: 160,
            render: (occurredAt: string) => (
                <div className="flex items-center gap-1.5 text-xs text-gray-600 dark:text-gray-400">
                    <CalendarOutlined />
                    <span>{dayjs(occurredAt).format('DD/MM/YYYY HH:mm')}</span>
                </div>
            ),
            sorter: (a, b) => dayjs(a.occurred_at).valueOf() - dayjs(b.occurred_at).valueOf(),
        },
        {
            title: 'Tham chiếu',
            dataIndex: 'reference_entry_id',
            key: 'reference_entry_id',
            width: 100,
            render: (refId: number | null) => (
                <Text type="secondary" className="text-xs">{refId ?? '--'}</Text>
            ),
        },
        ...(canUpdate
            ? [
                  {
                      title: 'Hành động',
                      key: 'action',
                      width: 110,
                      render: (_: unknown, record: BonusPointResponse) => (
                          <Space size="small">
                              {record.entry_type === 'AWARD' && (
                                  <Tooltip title="Hoàn tác điểm cộng">
                                      <Button
                                          type="text"
                                          size="small"
                                          icon={<UndoOutlined className="text-red-500 hover:text-red-600" />}
                                          onClick={() => handleOpenReverse(record)}
                                      />
                                  </Tooltip>
                              )}
                          </Space>
                      ),
                  },
              ]
            : []),
    ];

    return (
        <motion.div
            variants={containerVariants}
            initial="hidden"
            animate="visible"
            className="p-4 md:p-6"
        >
            <motion.div variants={itemVariants} className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
                <Card className="rounded-xl border border-emerald-100 dark:border-emerald-950/40 bg-gradient-to-br from-emerald-50/50 to-white dark:from-emerald-950/20 dark:to-gray-900 shadow-sm">
                    <div className="flex items-center justify-between">
                        <div>
                            <Text type="secondary" className="text-xs uppercase tracking-wider font-semibold">Điểm cộng hiệu lực</Text>
                            <div className="text-2xl font-bold text-emerald-700 dark:text-emerald-400 mt-1">{stats.netPoints >= 0 ? `+${stats.netPoints}` : stats.netPoints}</div>
                            <Text type="secondary" className="text-xs">{stats.totalCount} lượt ghi nhận</Text>
                        </div>
                        <div className="w-10 h-10 rounded-xl bg-emerald-100 dark:bg-emerald-900/50 text-emerald-600 flex items-center justify-center text-lg">
                            <TrophyOutlined />
                        </div>
                    </div>
                </Card>

                <Card className="rounded-xl border border-blue-100 dark:border-blue-950/40 bg-gradient-to-br from-blue-50/50 to-white dark:from-blue-950/20 dark:to-gray-900 shadow-sm">
                    <div className="flex items-center justify-between">
                        <div>
                            <Text type="secondary" className="text-xs uppercase tracking-wider font-semibold">Đã cộng (AWARD)</Text>
                            <div className="text-2xl font-bold text-blue-700 dark:text-blue-400 mt-1">+{stats.awardedPoints}</div>
                            <Text type="secondary" className="text-xs">{stats.awardCount} lượt cộng điểm</Text>
                        </div>
                        <div className="w-10 h-10 rounded-xl bg-blue-100 dark:bg-blue-900/50 text-blue-600 flex items-center justify-center text-lg">
                            <ClockCircleOutlined />
                        </div>
                    </div>
                </Card>

                <Card className="rounded-xl border border-red-100 dark:border-red-950/40 bg-gradient-to-br from-red-50/50 to-white dark:from-red-950/20 dark:to-gray-900 shadow-sm">
                    <div className="flex items-center justify-between">
                        <div>
                            <Text type="secondary" className="text-xs uppercase tracking-wider font-semibold">Đã hoàn tác (REVERSAL)</Text>
                            <div className="text-2xl font-bold text-red-700 dark:text-red-400 mt-1">-{stats.reversedPoints}</div>
                            <Text type="secondary" className="text-xs">{stats.reversalCount} lượt hoàn tác</Text>
                        </div>
                        <div className="w-10 h-10 rounded-xl bg-red-100 dark:bg-red-900/50 text-red-600 flex items-center justify-center text-lg">
                            <UndoOutlined />
                        </div>
                    </div>
                </Card>
            </motion.div>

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
                            <Text type="secondary" className="text-xs md:text-sm">Sổ cái điểm cộng và hoàn tác điểm</Text>
                        </div>
                    </Space>
                    {canCreate && (
                        <Button
                            type="primary"
                            icon={<PlusOutlined />}
                            onClick={() => setIsModalOpen(true)}
                            className="w-full md:w-auto bg-gradient-to-r from-emerald-600 to-teal-600 border-none shadow-md h-10 px-6 font-semibold"
                        >
                            Thêm Điểm cộng
                        </Button>
                    )}
                </motion.div>

                <motion.div variants={itemVariants} className="mb-6 p-4 bg-gray-50/70 dark:bg-gray-800/40 rounded-xl border border-gray-100 dark:border-gray-800 flex flex-wrap gap-4 items-center">
                    <div className="w-full sm:w-60">
                        <Select
                            allowClear
                            showSearch
                            placeholder="Lọc theo thành viên"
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
                                    {u.name} ({u.email})
                                </Option>
                            ))}
                        </Select>
                    </div>

                    <div className="w-full sm:w-52">
                        <Select
                            allowClear
                            placeholder="Lọc loại bút toán"
                            className="w-full"
                            value={filterEntryType}
                            onChange={(val) => {
                                setFilterEntryType(val);
                                resetPage();
                            }}
                        >
                            <Option value="AWARD">AWARD (cộng điểm)</Option>
                            <Option value="REVERSAL">REVERSAL (hoàn tác)</Option>
                        </Select>
                    </div>

                    <div className="w-full sm:w-44">
                        <DatePicker
                            picker="month"
                            placeholder="Lọc theo Tháng/Năm"
                            className="w-full"
                            value={filterDate}
                            onChange={(val) => {
                                setFilterDate(val);
                                resetPage();
                            }}
                            format="MM/YYYY"
                        />
                    </div>

                    {(filterUserId !== undefined || filterEntryType !== undefined || filterDate !== null) && (
                        <Button
                            type="link"
                            onClick={() => {
                                setFilterUserId(undefined);
                                setFilterEntryType(undefined);
                                setFilterDate(null);
                                resetPage();
                            }}
                            className="p-0 text-emerald-600 text-xs"
                        >
                            Xóa bộ lọc
                        </Button>
                    )}
                </motion.div>

                {balance && filterUserId && (
                    <motion.div variants={itemVariants} className="mb-4 mx-3 md:mx-0 flex flex-wrap gap-2">
                        <Tag color="green">Điểm cộng hiệu lực: {balance.net_points}</Tag>
                    </motion.div>
                )}

                <motion.div variants={itemVariants}>
                    <Table
                        columns={columns}
                        dataSource={bonusPoints}
                        rowKey="id"
                        loading={isLoading}
                        pagination={getPaginationProps(bonusPointsData?.pagination)}
                        className="rounded-lg overflow-hidden border border-gray-100 dark:border-gray-800"
                        locale={{ emptyText: 'Chưa có ghi nhận điểm cộng nào' }}
                    />
                </motion.div>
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
                        Điểm cộng #{reverseItem.id} của User #{reverseItem.user_id}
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
