import React, { useState } from 'react';
import { Button, Card, Typography } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import { useUserOptions } from '@/features/users';
import { useTeams } from '@/features/teams';
import {
  useExpenses,
  useExpenseSummary,
} from '@/features/expense/hooks/useExpense';
import { useExpenseFilters } from '@/features/expense/hooks/useExpenseFilters';
import { useExpenseActions } from '@/features/expense/hooks/useExpenseActions';
import type { ExpenseInvoice } from '@/features/expense/types/expense.types';
import { CreateExpenseModal } from '@/features/expense/components/CreateExpenseModal';
import { UpdateExpenseModal } from '@/features/expense/components/UpdateExpenseModal';
import { ExpenseFilterBar } from '@/features/expense/components/ExpenseFilterBar';
import { ExpenseFilterDrawer } from '@/features/expense/components/ExpenseFilterDrawer';
import {
  ExpenseMobileSummary,
  ExpenseSummaryStats,
} from '@/features/expense/components/ExpenseSummaryStats';
import { ExpenseTableSection } from '@/features/expense/components/ExpenseTableSection';
import { useTablePagination } from '@/hooks/useTablePagination';

const { Text } = Typography;

const ExpenseManagementPage: React.FC = () => {
  // Pagination hook
  const { page, pageSize, resetPage, getPaginationProps } = useTablePagination();

  // Filters: Selected Spender, Team, Fund, Status, Month/Year, Search
  const filters = useExpenseFilters({ onFilterChange: resetPage });

  const { data: usersData } = useUserOptions();
  const { data: teamsData } = useTeams();
  const users = usersData || [];
  const teams = teamsData || [];

  // Modals state
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [editingExpense, setEditingExpense] = useState<ExpenseInvoice | null>(null);

  // Queries & Mutations
  const { data: expensesData, isLoading: isLoadingExpenses } = useExpenses(
    filters.getExpenseQueryParams(page, pageSize)
  );
  const expenses = expensesData || [];
  const totalCount = expensesData?.pagination?.total ?? expenses.length;

  const { data: summary, isLoading: isLoadingSummary } = useExpenseSummary(
    filters.summaryQueryParams
  );

  const { handleToggleStatus, handleDelete, isStatusUpdating } = useExpenseActions();

  return (
    <div className="space-y-4">
      {/* Action Header */}
      <div className="flex justify-between items-center mb-2">
        <Text type="secondary" className="text-xs font-medium">Danh sách & Thống kê các khoản chi tiêu của hệ thống</Text>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          className="bg-indigo-600 border-none font-semibold rounded-lg shadow-md hover:bg-indigo-700"
          onClick={() => setIsCreateModalOpen(true)}
        >
          Tạo hóa đơn xuất ra
        </Button>
      </div>

      <ExpenseSummaryStats summary={summary} isLoading={isLoadingSummary} />

      <ExpenseMobileSummary summary={summary} isLoading={isLoadingSummary} />

      {/* Main Table Card */}
      <Card className="shadow-sm border-gray-100">
        <ExpenseFilterBar filters={filters} users={users} teams={teams} />

        <ExpenseFilterDrawer filters={filters} users={users} teams={teams} />

        <ExpenseTableSection
          expenses={expenses}
          isLoading={isLoadingExpenses}
          pagination={getPaginationProps(totalCount)}
          isStatusUpdating={isStatusUpdating}
          onToggleStatus={handleToggleStatus}
          onEdit={setEditingExpense}
          onDelete={handleDelete}
        />
      </Card>

      {/* Modals */}
      <CreateExpenseModal
        open={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
      />
      <UpdateExpenseModal
        open={!!editingExpense}
        expense={editingExpense}
        onClose={() => setEditingExpense(null)}
      />
    </div>
  );
};

export default ExpenseManagementPage;
