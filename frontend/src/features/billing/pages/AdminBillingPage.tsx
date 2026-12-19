import { Card, Button, Typography, Space, Grid, Tabs, Tooltip } from 'antd';
import { PlusOutlined, AuditOutlined, CalendarOutlined, BarChartOutlined, ImportOutlined, ExportOutlined } from '@ant-design/icons';
import { motion, type Variants } from 'motion/react';
import { useAllInvoices, useBillingSummary } from '@/features/billing/hooks/useBilling';
import { useUserOptions } from '@/features/users';
import { useTeamOptions } from '@/features/teams';
import { useTablePagination } from '@/hooks';
import { useAuth } from '@/features/auth';
import { BillingPermission } from '@/features/rbac/types/rbac.types';

// Hooks
import { useInvoiceFilters } from '../hooks/useInvoiceFilters';
import { useInvoiceModals } from '../hooks/useInvoiceModals';
import { useInvoiceActions } from '../hooks/useInvoiceActions';

// Sub-components
import BillingTable from '../components/BillingTable';
import InvoiceFilterBar from '../components/InvoiceFilterBar';
import InvoiceFilterDrawer from '../components/InvoiceFilterDrawer';
import InvoiceSummaryStats from '../components/InvoiceSummaryStats';
import InvoiceModals from '../components/InvoiceModals';
import BillingMatrixReport from '../components/BillingMatrixReport';
import ExpenseManagementPage from '../../expense/pages/ExpenseManagementPage';

const { Title, Text } = Typography;
const { useBreakpoint } = Grid;

const containerVariants: Variants = {
  hidden: { opacity: 0 },
  visible: { opacity: 1, transition: { staggerChildren: 0.1 } }
};

const itemVariants: Variants = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { duration: 0.4, ease: "easeOut" } }
};

const AdminBillingPage = () => {
  const screens = useBreakpoint();
  const { hasPermission } = useAuth();
  const canCreate = hasPermission(BillingPermission.CREATE);
  const { page, pageSize, resetPage, getPaginationProps } = useTablePagination();

  const filterState = useInvoiceFilters();
  const modals = useInvoiceModals();
  const actions = useInvoiceActions(modals);

  const { data: invoicesData, isLoading } = useAllInvoices(filterState.listFilters, page, pageSize);
  const invoices = invoicesData ?? [];
  const { data: usersData } = useUserOptions();
  const users = usersData ?? [];
  const { data: teamsData } = useTeamOptions();
  const teams = teamsData ?? [];

  // Billing summary from backend across all matching invoices (not affected by pagination)
  const { data: summary, isLoading: isLoadingSummary } = useBillingSummary(filterState.summaryFilters);

  const tabItems = [
    {
      key: '1',
      label: (
        <span className="flex items-center gap-2 px-2">
          <ImportOutlined />
          Hóa đơn nhập vào (Thu)
        </span>
      ),
      children: (
        <div className="p-4">
          <InvoiceSummaryStats
            summary={summary}
            isLoading={isLoadingSummary}
            isSummaryModalOpen={modals.isSummaryModalOpen}
            onOpenSummaryModal={modals.openSummaryModal}
            onCloseSummaryModal={modals.closeSummaryModal}
          />

          <InvoiceFilterBar filterState={filterState} users={users} teams={teams} resetPage={resetPage} onOpenFilterDrawer={modals.openFilterDrawer} />

          <InvoiceFilterDrawer filterState={filterState} users={users} teams={teams} resetPage={resetPage} isOpen={modals.isFilterDrawerOpen} onClose={modals.closeFilterDrawer} />

          <BillingTable
            invoices={invoices}
            isLoading={isLoading}
            users={users}
            onViewDetail={modals.openDetailModal}
            onEdit={modals.openUpdateModal}
            onDelete={actions.handleDelete}
            deletingId={actions.deleteInvoice.isPending ? modals.selectedInvoiceId : null}
            pagination={getPaginationProps(invoicesData?.pagination)}
            onUpdateStatus={actions.handleUpdateStatus}
            updatingStatusId={actions.updateInvoiceStatus.isPending ? (actions.updateInvoiceStatus.variables?.id ?? null) : null}
          />
        </div>
      ),
    },
    {
      key: '2',
      label: (
        <span className="flex items-center gap-2 px-2">
          <ExportOutlined />
          Hóa đơn xuất ra (Chi)
        </span>
      ),
      children: (
        <div className="p-4 bg-gray-50/30">
          <ExpenseManagementPage />
        </div>
      ),
    },
    {
      key: '3',
      label: (
        <span className="flex items-center gap-2 px-2">
          <BarChartOutlined />
          Báo cáo tổng hợp
        </span>
      ),
      children: (
        <div className="p-4 bg-gray-50 border-t border-gray-100">
          <BillingMatrixReport />
        </div>
      ),
    },
  ];

  return (
    <motion.div
      variants={containerVariants}
      initial="hidden"
      animate="visible"
      className="p-4 md:p-6 bg-[#f8fafc] min-h-full"
    >
      <motion.div variants={itemVariants}>
        <Card
          className="shadow-sm border-gray-100 rounded-xl overflow-hidden"
          styles={{
            header: { padding: '20px 24px', borderBottom: '1px solid #f1f5f9' },
            body: { padding: '0' }
          }}
          title={
            <Space size={12}>
              <div className="bg-indigo-50 p-2.5 rounded-xl text-indigo-600 shadow-sm">
                <AuditOutlined className="text-xl" />
              </div>
              <div className="flex flex-col">
                <Title level={4} className="mb-0! leading-tight">Quản lý Hóa đơn</Title>
                <Text type="secondary" className="text-xs font-medium opacity-70">Công cụ dành cho quản trị viên</Text>
              </div>
            </Space>
          }
          extra={
            <Space size={12}>
              <Tooltip title={!canCreate ? 'Bạn không có quyền tạo hóa đơn' : ''}>
                <span className="inline-block">
                  <Button
                    icon={<CalendarOutlined />}
                    onClick={modals.openMonthlyModal}
                    disabled={!canCreate}
                    className="h-10 px-6 font-semibold rounded-lg border-indigo-200 text-indigo-600 hover:text-indigo-700 hover:border-indigo-300 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    Tạo hóa đơn tháng
                  </Button>
                </span>
              </Tooltip>
              <Tooltip title={!canCreate ? 'Bạn không có quyền tạo hóa đơn' : ''}>
                <span className="inline-block">
                  <Button
                    type="primary"
                    icon={<PlusOutlined />}
                    onClick={modals.openCreateModal}
                    disabled={!canCreate}
                    className="bg-indigo-600 border-none h-10 px-6 font-semibold rounded-lg shadow-md hover:bg-indigo-700 transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                  >
                    Tạo hóa đơn
                  </Button>
                </span>
              </Tooltip>
            </Space>
          }
        >
          <Tabs
            items={tabItems}
            className="admin-billing-tabs"
            tabBarStyle={{ padding: '0 24px', marginBottom: 0, backgroundColor: '#fff' }}
          />
        </Card>
      </motion.div>

      {/* Modals */}
      <InvoiceModals modals={modals} actions={actions} users={users} isMobile={!screens.md} />
    </motion.div>
  );
};

export default AdminBillingPage;
