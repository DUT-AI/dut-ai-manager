import { useMemo, useState } from 'react';
import { Form, message } from 'antd';
import type { Dayjs } from 'dayjs';
import { useMatrixReport, useBillingSummary } from './useBilling';
import { useExpenses } from '@/features/expense/hooks/useExpense';
import { useUserOptions } from '@/features/users';
import { useTeams } from '@/features/teams';
import { ExpenseStatus } from '@/features/expense/types/expense.types';

export interface MatrixQueryParams {
  start_month: number;
  start_year: number;
  end_month: number;
  end_year: number;
  user_ids?: number[];
  team_id?: number;
  fund_code?: string;
}

export interface MatrixFilterFormValues {
  dateRange?: [Dayjs, Dayjs];
  startDate?: Dayjs;
  endDate?: Dayjs;
  user_ids?: number[];
  team_id?: number;
  fund_code?: string;
}

/**
 * Query, filter-form and derived totals state for the billing matrix report.
 */
export const useBillingMatrix = () => {
  const [form] = Form.useForm();
  const [isSummaryModalOpen, setIsSummaryModalOpen] = useState(false);
  const [isFilterDrawerOpen, setIsFilterDrawerOpen] = useState(false);

  const [queryParams, setQueryParams] = useState<MatrixQueryParams | null>(null);

  const { data: users = [] } = useUserOptions();
  const { data: teams = [] } = useTeams();
  const { data: invoices = [], isFetching } = useMatrixReport(queryParams!, !!queryParams);

  // General Summary Data (Incoming & Outgoing)
  const { data: incomingSummary } = useBillingSummary({
    team_id: queryParams?.team_id,
    fund_code: queryParams?.fund_code,
  });
  const { data: allOutgoingInvoices = [] } = useExpenses({
    team_id: queryParams?.team_id,
    fund_code: queryParams?.fund_code,
  });

  // Hóa đơn nhập vào (Thu)
  const incomingTotal = incomingSummary?.total_amount ?? 0;
  const incomingPaid = incomingSummary?.paid_amount ?? 0;
  const incomingUnpaid = incomingSummary?.unpaid_amount ?? 0;

  // Hóa đơn xuất ra (Chi)
  const outgoingTotal = useMemo(() => (allOutgoingInvoices ?? []).reduce((acc, curr) => acc + (curr.amount ?? 0), 0), [allOutgoingInvoices]);
  const outgoingPaid = useMemo(() => (allOutgoingInvoices ?? []).filter(exp => exp.status === ExpenseStatus.PAID).reduce((acc, curr) => acc + (curr.amount ?? 0), 0), [allOutgoingInvoices]);
  const outgoingUnpaid = useMemo(() => (allOutgoingInvoices ?? []).filter(exp => exp.status === ExpenseStatus.UNPAID).reduce((acc, curr) => acc + (curr.amount ?? 0), 0), [allOutgoingInvoices]);

  // Số dư đối ứng (Thu - Chi)
  const balanceTotal = incomingTotal - outgoingTotal;
  const balancePaid = incomingPaid - outgoingPaid;

  const activeFilterCount = useMemo(() => {
    if (!queryParams) return 0;
    let count = 1;
    if (queryParams.fund_code) count++;
    if (queryParams.team_id) count++;
    if (queryParams.user_ids?.length) count++;
    return count;
  }, [queryParams]);

  const selectedTeamId = Form.useWatch('team_id', form);

  const filteredUsers = useMemo(() => {
    if (!selectedTeamId) return users;
    const team = (teams ?? []).find(t => t.id === selectedTeamId);
    if (!team) return users;
    const memberIds = (team.members ?? []).map(m => m.user_id);
    return users.filter(u => memberIds.includes(u.id));
  }, [users, teams, selectedTeamId]);

  const openFilterDrawer = () => {
    const currentRange = form.getFieldValue('dateRange');
    if (currentRange && currentRange.length === 2) {
      form.setFieldsValue({
        startDate: currentRange[0],
        endDate: currentRange[1],
      });
    }
    setIsFilterDrawerOpen(true);
  };

  const closeFilterDrawer = () => setIsFilterDrawerOpen(false);

  const onFinish = (values: MatrixFilterFormValues) => {
    let start: Dayjs | undefined;
    let end: Dayjs | undefined;

    if (values.dateRange && values.dateRange.length === 2) {
      [start, end] = values.dateRange;
    } else if (values.startDate && values.endDate) {
      start = values.startDate;
      end = values.endDate;
      if (start.isAfter(end)) {
        [start, end] = [end, start];
      }
    }

    if (!start || !end) {
      message.warning('Vui lòng chọn kỳ hóa đơn');
      return;
    }

    form.setFieldsValue({
      dateRange: [start, end],
      startDate: start,
      endDate: end,
    });

    let user_ids = values.user_ids || [];

    // If a team is selected but no specific users, we might want to pass all user_ids of that team
    if (values.team_id && (!values.user_ids || values.user_ids.length === 0)) {
      user_ids = filteredUsers.map(u => u.id);
    }

    setQueryParams({
      start_month: start.month() + 1,
      start_year: start.year(),
      end_month: end.month() + 1,
      end_year: end.year(),
      user_ids: user_ids.length > 0 ? user_ids : undefined,
      team_id: values.team_id || undefined,
      fund_code: values.fund_code || undefined,
    });
    setIsFilterDrawerOpen(false);
  };

  const resetMatrix = () => {
    form.resetFields();
    setQueryParams(null);
    setIsFilterDrawerOpen(false);
  };

  const openSummaryModal = () => setIsSummaryModalOpen(true);
  const closeSummaryModal = () => setIsSummaryModalOpen(false);

  return {
    form,
    queryParams,
    users,
    teams,
    filteredUsers,
    invoices,
    isFetching,
    incomingTotal,
    incomingPaid,
    incomingUnpaid,
    outgoingTotal,
    outgoingPaid,
    outgoingUnpaid,
    balanceTotal,
    balancePaid,
    activeFilterCount,
    isSummaryModalOpen,
    isFilterDrawerOpen,
    openSummaryModal,
    closeSummaryModal,
    openFilterDrawer,
    closeFilterDrawer,
    onFinish,
    resetMatrix,
  };
};

export type UseBillingMatrixReturn = ReturnType<typeof useBillingMatrix>;
