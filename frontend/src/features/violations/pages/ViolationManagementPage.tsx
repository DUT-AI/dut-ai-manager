import { useMemo, useState } from 'react';
import { Button, Card, Space, Form, Modal, Input, message, Typography, Grid, Segmented } from 'antd';
import {
    PlusOutlined,
    WarningOutlined,
    UndoOutlined,
    AuditOutlined,
    UnorderedListOutlined,
} from '@ant-design/icons';
import {
    useViolations,
    useCreateViolation,
    useWaiveViolation,
    useBulkWaiveViolations,
} from '../hooks/useViolations';
import { useAuth } from '@/features/auth';
import { ViolationPermission } from '@/features/rbac/types/rbac.types';
import type {
    ViolationResponse,
    ViolationCreate,
    ViolationChargeStatus,
} from '@/features/violations/types/violation.types';
import { useUserOptions } from '@/features/users';
import dayjs from 'dayjs';
import { motion, type Variants } from 'motion/react';

import ViolationFilter from '../components/ViolationFilter';
import ViolationTable from '../components/ViolationTable';
import ViolationMobileList from '../components/ViolationMobileList';
import ViolationFormModal from '../components/ViolationFormModal';
import ViolationDetailDrawer from '../components/ViolationDetailDrawer';
import { useTablePagination } from '@/hooks';

const { Title, Text } = Typography;
const { TextArea } = Input;

const containerVariants: Variants = {
    hidden: { opacity: 0 },
    visible: {
        opacity: 1,
        transition: {
            staggerChildren: 0.08
        }
    }
};

const itemVariants: Variants = {
    hidden: { opacity: 0, y: 16 },
    visible: {
        opacity: 1,
        y: 0,
        transition: { duration: 0.35, ease: "easeOut" }
    }
};

const ViolationManagementPage = () => {
    const { hasPermission } = useAuth();
    const screens = Grid.useBreakpoint();

    const { page, pageSize, resetPage, getPaginationProps } = useTablePagination();

    const [viewMode, setViewMode] = useState<'violations' | 'ledger'>('violations');
    const [filterUserId, setFilterUserId] = useState<number | undefined>(undefined);
    const [filterDate, setFilterDate] = useState<dayjs.Dayjs | null>(null);
    const [filterStatus, setFilterStatus] = useState<ViolationChargeStatus | undefined>(undefined);
    const [filterEntryType, setFilterEntryType] = useState<'CHARGE' | 'WAIVER' | undefined>(undefined);

    const month = filterDate ? filterDate.month() + 1 : undefined;
    const year = filterDate ? filterDate.year() : undefined;

    const handleViewModeChange = (mode: 'violations' | 'ledger') => {
        setViewMode(mode);
        setSelectedRowKeys([]);
        resetPage();
    };

    const handleFilterUserChange = (userId: number | undefined) => {
        setFilterUserId(userId);
        resetPage();
    };

    const handleFilterDateChange = (date: dayjs.Dayjs | null) => {
        setFilterDate(date);
        resetPage();
    };

    const handleFilterStatusChange = (status: ViolationChargeStatus | undefined) => {
        setFilterStatus(status);
        setSelectedRowKeys([]);
        resetPage();
    };

    const handleFilterEntryTypeChange = (entryType: 'CHARGE' | 'WAIVER' | undefined) => {
        setFilterEntryType(entryType);
        resetPage();
    };

    const { data: violationsResult, isLoading } = useViolations({
        page,
        pageSize,
        userId: filterUserId,
        entryType: viewMode === 'violations' ? 'CHARGE' : filterEntryType,
        status: viewMode === 'violations' ? filterStatus : undefined,
        month,
        year,
    });
    const violations = violationsResult?.data ?? [];
    const paginationMeta = violationsResult?.pagination;


    const { data: users = [] } = useUserOptions();
    const userNameById = useMemo(() => {
        const map: Record<number, string> = {};
        users.forEach((user) => {
            map[user.id] = user.name;
        });
        return map;
    }, [users]);

    const createViolation = useCreateViolation();
    const waiveViolation = useWaiveViolation();
    const bulkWaiveViolations = useBulkWaiveViolations();

    const [selectedRowKeys, setSelectedRowKeys] = useState<number[]>([]);

    const [isModalOpen, setIsModalOpen] = useState(false);
    const [form] = Form.useForm();

    const [detailItem, setDetailItem] = useState<ViolationResponse | null>(null);
    const [isDetailOpen, setIsDetailOpen] = useState(false);

    const [waiveTarget, setWaiveTarget] = useState<ViolationResponse | null>(null);
    const [isBulkWaiveOpen, setIsBulkWaiveOpen] = useState(false);
    const [waiveReason, setWaiveReason] = useState('');
    const [waiveLoading, setWaiveLoading] = useState(false);

    const canCreate = hasPermission(ViolationPermission.CREATE);
    const canUpdate = hasPermission(ViolationPermission.UPDATE);

    const handleCreate = async (values: Record<string, unknown>) => {
        try {
            const occurredAt =
                (values.occurred_at as { toISOString?: () => string })?.toISOString?.() ||
                String(values.occurred_at);
            const formattedValues: ViolationCreate = {
                user_ids: values.user_ids as number[],
                reason: values.reason as string,
                occurred_at: occurredAt,
            };
            await createViolation.mutateAsync(formattedValues);
            message.success('Ghi nhận vi phạm thành công');
            setIsModalOpen(false);
            form.resetFields();
        } catch (error: unknown) {
            const err = error as { response?: { data?: { message?: string } } };
            message.error(err?.response?.data?.message || 'Thao tác thất bại');
        }
    };

    const handleOpenWaive = (item: ViolationResponse) => {
        setWaiveTarget(item);
        setIsBulkWaiveOpen(false);
        setWaiveReason('');
        setIsDetailOpen(false);
    };

    const handleOpenBulkWaive = () => {
        if (selectedRowKeys.length === 0) return;
        setWaiveTarget(null);
        setIsBulkWaiveOpen(true);
        setWaiveReason('');
    };

    const handleConfirmWaive = async () => {
        const trimmed = waiveReason.trim();
        if (!trimmed) {
            message.warning('Vui lòng nhập lý do gỡ phạt');
            return;
        }
        try {
            setWaiveLoading(true);
            if (isBulkWaiveOpen) {
                await bulkWaiveViolations.mutateAsync({
                    entry_ids: selectedRowKeys,
                    reason: trimmed,
                });
                message.success(`Đã gỡ phạt ${selectedRowKeys.length} vi phạm`);
                setSelectedRowKeys([]);
                setIsBulkWaiveOpen(false);
            } else if (waiveTarget) {
                await waiveViolation.mutateAsync({
                    entryId: waiveTarget.id,
                    data: { reason: trimmed },
                });
                message.success('Gỡ phạt vi phạm thành công');
                setWaiveTarget(null);
                setIsDetailOpen(false);
            }
            setWaiveReason('');
        } catch (error: unknown) {
            const err = error as { response?: { data?: { message?: string } } };
            message.error(err?.response?.data?.message || 'Gỡ phạt thất bại');
        } finally {
            setWaiveLoading(false);
        }
    };

    const handleOpenDetail = (item: ViolationResponse) => {
        setDetailItem(item);
        setIsDetailOpen(true);
    };

    return (
        <motion.div
            variants={containerVariants}
            initial="hidden"
            animate="visible"
            className="p-4 md:p-6"
        >
            <Card
                className={!screens.md ? "bg-transparent shadow-none border-none" : "shadow-sm border-gray-100 rounded-xl overflow-hidden"}
                styles={{ body: { padding: !screens.md ? 0 : undefined } }}
            >
                <motion.div variants={itemVariants} className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-6 px-3 md:px-0">
                    <Space size="middle">
                        <div className="hidden md:flex w-12 h-12 rounded-xl bg-red-50 items-center justify-center text-red-500">
                            <WarningOutlined className="text-2xl" />
                        </div>
                        <div>
                            <Title level={3} className="text-xl md:text-2xl mt-4 text-red-600">Quản lý Vi phạm</Title>
                            <Text type="secondary" className="text-xs md:text-sm">Theo dõi tổng hợp vi phạm và gỡ phạt thành viên</Text>
                        </div>
                    </Space>
                    {canCreate && (
                        <Button
                            type="primary"
                            icon={<PlusOutlined />}
                            onClick={() => {
                                form.resetFields();
                                form.setFieldsValue({ occurred_at: dayjs() });
                                setIsModalOpen(true);
                            }}
                            className="w-full md:w-auto bg-linear-to-r from-red-500 to-orange-500 border-none shadow-md h-10 px-6 font-semibold"
                        >
                            Thêm Vi phạm
                        </Button>
                    )}
                </motion.div>

                <motion.div variants={itemVariants}>
                    <ViolationFilter
                        viewMode={viewMode}
                        filterUserId={filterUserId}
                        setFilterUserId={handleFilterUserChange}
                        filterDate={filterDate}
                        setFilterDate={handleFilterDateChange}
                        filterStatus={filterStatus}
                        setFilterStatus={handleFilterStatusChange}
                        filterEntryType={filterEntryType}
                        setFilterEntryType={handleFilterEntryTypeChange}
                    />
                </motion.div>

                <motion.div variants={itemVariants} className="mb-4 px-3 md:px-0 flex flex-wrap items-center justify-between gap-2">
                    <Segmented
                        value={viewMode}
                        onChange={(val) => handleViewModeChange(val as 'violations' | 'ledger')}
                        options={[
                            {
                                label: (
                                    <Space size={6}>
                                        <UnorderedListOutlined />
                                        <span>Danh sách vi phạm</span>
                                    </Space>
                                ),
                                value: 'violations',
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
                        ]}
                    />
                </motion.div>

                {viewMode === 'violations' && selectedRowKeys.length > 0 && canUpdate && (
                    <motion.div
                        initial={{ opacity: 0, y: -6 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="my-3 p-3 rounded-xl bg-red-50/90 dark:bg-red-950/40 border border-red-200 dark:border-red-800/60 flex items-center justify-between flex-wrap gap-2 shadow-xs"
                    >
                        <div className="flex items-center gap-2">
                            <span className="inline-flex items-center justify-center min-w-[24px] h-6 px-1.5 rounded-full bg-red-100 text-red-700 dark:bg-red-900/60 dark:text-red-200 text-xs font-bold">
                                {selectedRowKeys.length}
                            </span>
                            <span className="text-sm font-medium text-red-900 dark:text-red-200">
                                Đã chọn <b>{selectedRowKeys.length}</b> vi phạm đang hiệu lực
                            </span>
                        </div>
                        <Space size="small">
                            <Button
                                size="small"
                                onClick={() => setSelectedRowKeys([])}
                                disabled={waiveLoading}
                                className="text-xs rounded-lg"
                            >
                                Bỏ chọn
                            </Button>
                            <Button
                                type="primary"
                                size="small"
                                icon={<UndoOutlined />}
                                onClick={handleOpenBulkWaive}
                                loading={waiveLoading}
                                className="text-xs font-semibold rounded-lg shadow-xs"
                            >
                                Gỡ phạt hàng loạt ({selectedRowKeys.length})
                            </Button>
                        </Space>
                    </motion.div>
                )}

                {!screens.md ? (
                    <motion.div variants={itemVariants}>
                        <ViolationMobileList
                            viewMode={viewMode}
                            violations={violations}
                            isLoading={isLoading}
                            userNameById={userNameById}
                            canUpdate={canUpdate}
                            selectedRowKeys={selectedRowKeys}
                            onSelectionChange={setSelectedRowKeys}
                            onViewDetail={handleOpenDetail}
                            onWaive={handleOpenWaive}
                        />
                    </motion.div>
                ) : (
                    <motion.div variants={itemVariants}>
                        <ViolationTable
                            viewMode={viewMode}
                            violations={violations}
                            isLoading={isLoading}
                            userNameById={userNameById}
                            paginationProps={getPaginationProps(paginationMeta?.total)}
                            canUpdate={canUpdate}
                            selectedRowKeys={selectedRowKeys}
                            onSelectionChange={setSelectedRowKeys}
                            onWaive={handleOpenWaive}
                            onRowClick={handleOpenDetail}
                        />
                    </motion.div>
                )}
            </Card>

            <ViolationFormModal
                isOpen={isModalOpen}
                onCancel={() => setIsModalOpen(false)}
                onFinish={handleCreate}
                loading={createViolation.isPending}
                form={form}
                isMobile={!screens.md}
            />

            <ViolationDetailDrawer
                isOpen={isDetailOpen}
                onClose={() => setIsDetailOpen(false)}
                detailItem={detailItem}
                userNameById={userNameById}
                canUpdate={canUpdate}
                onWaive={handleOpenWaive}
                isMobile={!screens.md}
            />

            <Modal
                title={isBulkWaiveOpen ? `Gỡ phạt ${selectedRowKeys.length} vi phạm` : 'Gỡ phạt vi phạm'}
                open={isBulkWaiveOpen || waiveTarget !== null}
                onCancel={() => {
                    setIsBulkWaiveOpen(false);
                    setWaiveTarget(null);
                    setWaiveReason('');
                }}
                onOk={handleConfirmWaive}
                confirmLoading={waiveLoading}
                okText="Gỡ phạt"
                cancelText="Hủy"
                destroyOnClose
            >
                {waiveTarget && (
                    <div className="mb-3 text-sm text-gray-600">
                        Vi phạm #{waiveTarget.id} của {waiveTarget.user?.name || userNameById[waiveTarget.user_id] || `User #${waiveTarget.user_id}`}
                    </div>
                )}
                <TextArea
                    rows={3}
                    value={waiveReason}
                    onChange={(e) => setWaiveReason(e.target.value)}
                    placeholder="Nhập lý do gỡ phạt"
                />
            </Modal>
        </motion.div>
    );
};

export default ViolationManagementPage;
