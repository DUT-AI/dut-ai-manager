import React, { useMemo, useState } from 'react';
import { Card, Button, Typography, Space, Grid, Modal, Input, Segmented, message } from 'antd';
import { PlusOutlined, FileTextOutlined, BarChartOutlined, UnorderedListOutlined } from '@ant-design/icons';
import type dayjs from 'dayjs';
import { motion, type Variants } from 'motion/react';

import { useAuth } from '@/features/auth';
import { PermissionRequestPermission, ReportPermission } from '@/features/rbac/types/rbac.types';
import type { PermissionRequestCreate, PermissionRequestResponse } from '@/features/activity/types/activity.types';
import { useUserOptions } from '@/features/users';
import { LedgerSummaryView } from '@/features/academic-report';

import {
    usePermissionRequests,
    useCreatePermissionRequest,
    useApprovePermissionRequest,
    useRejectPermissionRequest,
    useCancelPermissionRequest,
} from '../hooks/usePermissionRequests';

import {
    PermissionFilterBar,
    PermissionTable,
    PermissionMobileList,
    PermissionFormModal,
    PermissionDetailDrawer,
} from '../components/permissions';
import { useTablePagination, useViewMode, type LedgerViewMode } from '@/hooks';

const { Title, Text } = Typography;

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

type PermissionAction = 'approve' | 'reject' | 'cancel';

const PermissionManagementPage: React.FC = () => {
    const { hasPermission } = useAuth();
    const screens = Grid.useBreakpoint();

    // Filter states
    const [filterDate, setFilterDate] = useState<dayjs.Dayjs | null>(null);
    const [filterMonth, setFilterMonth] = useState<number | undefined>();
    const [filterYear, setFilterYear] = useState<number | undefined>();
    const [filterCategory, setFilterCategory] = useState<string | undefined>();
    const [filterUserId, setFilterUserId] = useState<number | undefined>();

    // Modal & Drawer states
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [detailItem, setDetailItem] = useState<PermissionRequestResponse | null>(null);
    const [isDetailOpen, setIsDetailOpen] = useState(false);

    // Action modal state
    const [actionType, setActionType] = useState<PermissionAction | null>(null);
    const [actionItem, setActionItem] = useState<PermissionRequestResponse | null>(null);
    const [actionNote, setActionNote] = useState('');
    const [actionLoading, setActionLoading] = useState(false);

    // Pagination
    const { page, pageSize, resetPage, getPaginationProps } = useTablePagination();

    // View mode (Danh sách / Tổng hợp)
    const { viewMode, setViewMode, isSummary } = useViewMode();

    const { data: users = [] } = useUserOptions();
    const userNameById = useMemo(() => {
        const map: Record<number, string> = {};
        users.forEach((user) => {
            map[user.id] = user.name;
        });
        return map;
    }, [users]);

    // Queries & Mutations
    const { data: permissions = [], isLoading } = usePermissionRequests({
        month: filterMonth,
        year: filterYear,
        category: filterCategory,
        userId: filterUserId,
        page,
        pageSize,
    });
    const totalCount = permissions.pagination?.total ?? permissions.length;

    const createPermission = useCreatePermissionRequest();
    const approvePermission = useApprovePermissionRequest();
    const rejectPermission = useRejectPermissionRequest();
    const cancelPermission = useCancelPermissionRequest();

    // Permissions
    const canCreate = hasPermission(PermissionRequestPermission.CREATE);
    const canApprove = hasPermission(PermissionRequestPermission.UPDATE);
    const canReject = hasPermission(PermissionRequestPermission.UPDATE);
    const canCancel = hasPermission(PermissionRequestPermission.UPDATE);
    const canViewSummary = hasPermission(ReportPermission.READ_ALL);

    const getErrorMessage = (error: unknown, fallback: string): string => {
        if (typeof error === 'object' && error !== null && 'response' in error) {
            const response = (error as { response?: { data?: { message?: string } } }).response;
            if (response?.data?.message) return response.data.message;
        }
        return fallback;
    };

    const handleCreate = async (formattedValues: PermissionRequestCreate) => {
        try {
            await createPermission.mutateAsync(formattedValues);
            message.success('Tạo đơn xin phép thành công');
            setIsModalOpen(false);
        } catch (error: unknown) {
            message.error(getErrorMessage(error, 'Thao tác thất bại'));
            throw error;
        }
    };

    const handleOpenAction = (type: PermissionAction, item: PermissionRequestResponse) => {
        setActionType(type);
        setActionItem(item);
        setActionNote('');
        setIsDetailOpen(false);
    };

    const handleConfirmAction = async () => {
        if (!actionType || !actionItem) return;
        const trimmed = actionNote.trim();

        if (actionType === 'reject' && !trimmed) {
            message.warning('Vui lòng nhập lý do từ chối');
            return;
        }
        if (actionType === 'cancel' && !trimmed) {
            message.warning('Vui lòng nhập lý do hủy đơn');
            return;
        }

        try {
            setActionLoading(true);
            if (actionType === 'approve') {
                await approvePermission.mutateAsync({
                    id: actionItem.id,
                    data: { decision_note: trimmed || undefined },
                });
                message.success('Duyệt đơn xin phép thành công');
            } else if (actionType === 'reject') {
                await rejectPermission.mutateAsync({
                    id: actionItem.id,
                    data: { decision_note: trimmed },
                });
                message.success('Từ chối đơn xin phép thành công');
            } else {
                await cancelPermission.mutateAsync({
                    id: actionItem.id,
                    data: { cancel_reason: trimmed },
                });
                message.success('Hủy đơn xin phép thành công');
            }
            setActionType(null);
            setActionItem(null);
            setActionNote('');
        } catch (error: unknown) {
            message.error(getErrorMessage(error, 'Thao tác thất bại'));
        } finally {
            setActionLoading(false);
        }
    };

    const handleViewDetail = (item: PermissionRequestResponse) => {
        setDetailItem(item);
        setIsDetailOpen(true);
    };

    const handleResetFilter = () => {
        setFilterDate(null);
        setFilterMonth(undefined);
        setFilterYear(undefined);
        setFilterCategory(undefined);
        setFilterUserId(undefined);
        resetPage();
    };

    const actionTitle =
        actionType === 'approve'
            ? 'Duyệt đơn xin phép'
            : actionType === 'reject'
                ? 'Từ chối đơn xin phép'
                : 'Hủy đơn xin phép';

    const actionNoteLabel =
        actionType === 'approve'
            ? 'Ghi chú quyết định (không bắt buộc)'
            : actionType === 'reject'
                ? 'Lý do từ chối'
                : 'Lý do hủy đơn';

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
                {/* Header & Mobile Action Bar */}
                <motion.div variants={itemVariants} className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-6 px-3 md:px-0">
                    <Space size="middle">
                        <div className="hidden md:flex w-12 h-12 rounded-xl bg-indigo-50 items-center justify-center text-indigo-500">
                            <FileTextOutlined className="text-2xl" />
                        </div>
                        <div>
                            <Title level={3} className="text-xl md:text-2xl mt-4 text-[#4f46e5]">Quản lý Đơn xin phép</Title>
                            <Text type="secondary" className="text-xs md:text-sm">Danh sách và công cụ quản lý các yêu cầu</Text>
                        </div>
                    </Space>

                    <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 w-full md:w-auto">
                        {canViewSummary && (
                            <Segmented<LedgerViewMode>
                                block={false}
                                value={viewMode}
                                onChange={(val) => setViewMode(val)}
                                options={[
                                    { value: 'list', label: 'Danh sách', icon: <UnorderedListOutlined /> },
                                    { value: 'summary', label: 'Tổng hợp', icon: <BarChartOutlined /> },
                                ]}
                                className="self-start sm:self-auto shrink-0 font-medium"
                            />
                        )}

                        {canCreate && (
                            <Button
                                type="primary"
                                icon={<PlusOutlined />}
                                onClick={() => setIsModalOpen(true)}
                                className="flex-1 md:flex-initial bg-linear-to-r from-indigo-500 to-purple-600 border-none shadow-md h-10 px-6 font-semibold"
                            >
                                Tạo Đơn mới
                            </Button>
                        )}

                        {!screens.md && !isSummary && (
                            <PermissionFilterBar
                                filterDate={filterDate}
                                filterCategory={filterCategory}
                                filterUserId={filterUserId}
                                onDateChange={(date) => {
                                    setFilterDate(date);
                                    setFilterMonth(date ? date.month() + 1 : undefined);
                                    setFilterYear(date ? date.year() : undefined);
                                    resetPage();
                                }}
                                onCategoryChange={(val) => {
                                    setFilterCategory(val);
                                    resetPage();
                                }}
                                onUserChange={(val) => {
                                    setFilterUserId(val);
                                    resetPage();
                                }}
                                onReset={handleResetFilter}
                                isMobile={true}
                            />
                        )}
                    </div>
                </motion.div>

                {isSummary ? (
                    <LedgerSummaryView type="permission" />
                ) : (
                    <>
                        {/* Desktop Filter Bar */}
                        {screens.md && (
                            <motion.div variants={itemVariants}>
                                <PermissionFilterBar
                                    filterDate={filterDate}
                                    filterCategory={filterCategory}
                                    filterUserId={filterUserId}
                                    onDateChange={(date) => {
                                        setFilterDate(date);
                                        setFilterMonth(date ? date.month() + 1 : undefined);
                                        setFilterYear(date ? date.year() : undefined);
                                        resetPage();
                                    }}
                                    onCategoryChange={(val) => {
                                        setFilterCategory(val);
                                        resetPage();
                                    }}
                                    onUserChange={(val) => {
                                        setFilterUserId(val);
                                        resetPage();
                                    }}
                                    onReset={handleResetFilter}
                                    isMobile={false}
                                />
                            </motion.div>
                        )}

                        {/* List / Table */}
                        <motion.div variants={itemVariants}>
                            {!screens.md ? (
                                <PermissionMobileList
                                    permissions={permissions}
                                    isLoading={isLoading}
                                    userNameById={userNameById}
                                    canApprove={canApprove}
                                    canReject={canReject}
                                    canCancel={canCancel}
                                    onViewDetail={handleViewDetail}
                                    onApprove={(item) => handleOpenAction('approve', item)}
                                    onReject={(item) => handleOpenAction('reject', item)}
                                    onCancel={(item) => handleOpenAction('cancel', item)}
                                />
                            ) : (
                                <PermissionTable
                                    permissions={permissions}
                                    isLoading={isLoading}
                                    userNameById={userNameById}
                                    canApprove={canApprove}
                                    canReject={canReject}
                                    canCancel={canCancel}
                                    pagination={getPaginationProps(totalCount)}
                                    onViewDetail={handleViewDetail}
                                    onApprove={(item) => handleOpenAction('approve', item)}
                                    onReject={(item) => handleOpenAction('reject', item)}
                                    onCancel={(item) => handleOpenAction('cancel', item)}
                                />
                            )}
                        </motion.div>
                    </>
                )}
            </Card>

            <PermissionFormModal
                isOpen={isModalOpen}
                editingItem={null}
                confirmLoading={createPermission.isPending}
                onClose={() => setIsModalOpen(false)}
                onSubmit={handleCreate}
            />

            <PermissionDetailDrawer
                isOpen={isDetailOpen}
                item={detailItem}
                canApprove={canApprove}
                canReject={canReject}
                canCancel={canCancel}
                onClose={() => setIsDetailOpen(false)}
                onApprove={(item) => handleOpenAction('approve', item)}
                onReject={(item) => handleOpenAction('reject', item)}
                onCancel={(item) => handleOpenAction('cancel', item)}
            />

            <Modal
                title={actionTitle}
                open={actionType !== null}
                onCancel={() => {
                    setActionType(null);
                    setActionItem(null);
                    setActionNote('');
                }}
                onOk={handleConfirmAction}
                confirmLoading={actionLoading}
                okText="Xác nhận"
                cancelText="Hủy"
                destroyOnClose
            >
                {actionItem && (
                    <div className="mb-3 text-sm text-gray-600">
                        Đơn #{actionItem.id} của {actionItem.user?.name || userNameById[actionItem.user_id] || `User #${actionItem.user_id}`} ({actionItem.category})
                    </div>
                )}
                <Input.TextArea
                    rows={3}
                    value={actionNote}
                    onChange={(e) => setActionNote(e.target.value)}
                    placeholder={actionNoteLabel}
                />
            </Modal>
        </motion.div>
    );
};

export default PermissionManagementPage;
