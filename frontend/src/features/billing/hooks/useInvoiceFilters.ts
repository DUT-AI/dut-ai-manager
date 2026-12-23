import { useState } from 'react';
import dayjs from 'dayjs';

export interface InvoiceFilters {
  user?: number;
  team?: number;
  fund?: string;
  status?: string;
  period: dayjs.Dayjs | null;
  search: string;
}

export interface InvoiceListQueryFilters {
  user_id?: number;
  team_id?: number;
  fund_code?: string;
  status?: string;
  billing_period?: string;
  search?: string;
}

export interface InvoiceSummaryQueryFilters {
  user_id?: number;
  team_id?: number;
  fund_code?: string;
  billing_period?: string;
}

/**
 * All filter state for the admin billing invoice list,
 * plus the query-param mapping consumed by useAllInvoices / useBillingSummary.
 */
export const useInvoiceFilters = () => {
  const [filterUser, setFilterUser] = useState<number | undefined>(undefined);
  const [filterTeam, setFilterTeam] = useState<number | undefined>(undefined);
  const [filterFund, setFilterFund] = useState<string | undefined>(undefined);
  const [filterStatus, setFilterStatus] = useState<string | undefined>(undefined);
  const [filterPeriod, setFilterPeriod] = useState<dayjs.Dayjs | null>(null);
  const [filterSearch, setFilterSearch] = useState<string>('');

  const resetFilters = () => {
    setFilterUser(undefined);
    setFilterTeam(undefined);
    setFilterFund(undefined);
    setFilterStatus(undefined);
    setFilterPeriod(null);
  };

  const activeFilterCount = [
    filterUser,
    filterTeam,
    filterFund,
    filterStatus,
    filterPeriod,
  ].filter((val) => val !== undefined && val !== null).length;

  const billingPeriod = filterPeriod
    ? filterPeriod.startOf('month').format('YYYY-MM-DD')
    : undefined;

  const listFilters: InvoiceListQueryFilters = {
    user_id: filterUser,
    team_id: filterTeam,
    fund_code: filterFund,
    status: filterStatus,
    billing_period: billingPeriod,
    search: filterSearch || undefined,
  };

  const summaryFilters: InvoiceSummaryQueryFilters = {
    user_id: filterUser,
    team_id: filterTeam,
    fund_code: filterFund,
    billing_period: billingPeriod,
  };

  const filters: InvoiceFilters = {
    user: filterUser,
    team: filterTeam,
    fund: filterFund,
    status: filterStatus,
    period: filterPeriod,
    search: filterSearch,
  };

  return {
    filters,
    setFilterUser,
    setFilterTeam,
    setFilterFund,
    setFilterStatus,
    setFilterPeriod,
    setFilterSearch,
    resetFilters,
    activeFilterCount,
    listFilters,
    summaryFilters,
  };
};

export type UseInvoiceFiltersReturn = ReturnType<typeof useInvoiceFilters>;
