import { useCallback, useState } from 'react';
import dayjs from 'dayjs';
import type { ExpenseStatusType } from '../types/expense.types';

export interface UseExpenseFiltersOptions {
  /** Invoked after every filter change (used to reset table pagination). */
  onFilterChange?: () => void;
}

/**
 * Owns the expense list filter state (search, spender, fund, team, status,
 * period) plus derived query params for the expenses / summary endpoints.
 */
export const useExpenseFilters = (options: UseExpenseFiltersOptions = {}) => {
  const { onFilterChange } = options;

  // Filters: Selected Spender, Team, Fund, Status, Month/Year, Search
  const [filterSearch, setFilterSearchState] = useState('');
  const [filterSpender, setFilterSpenderState] = useState<number | undefined>(undefined);
  const [filterFund, setFilterFundState] = useState<string | undefined>(undefined);
  const [filterTeam, setFilterTeamState] = useState<number | undefined>(undefined);
  const [selectedStatus, setSelectedStatusState] = useState<ExpenseStatusType | undefined>(undefined);
  const [selectedPeriod, setSelectedPeriodState] = useState<dayjs.Dayjs | null>(null);

  const setFilterSearch = useCallback(
    (value: string) => {
      setFilterSearchState(value);
      onFilterChange?.();
    },
    [onFilterChange]
  );

  const setFilterSpender = useCallback(
    (value?: number) => {
      setFilterSpenderState(value);
      onFilterChange?.();
    },
    [onFilterChange]
  );

  const setFilterFund = useCallback(
    (value?: string) => {
      setFilterFundState(value);
      onFilterChange?.();
    },
    [onFilterChange]
  );

  const setFilterTeam = useCallback(
    (value?: number) => {
      setFilterTeamState(value);
      onFilterChange?.();
    },
    [onFilterChange]
  );

  const setSelectedStatus = useCallback(
    (value?: ExpenseStatusType) => {
      setSelectedStatusState(value);
      onFilterChange?.();
    },
    [onFilterChange]
  );

  const setSelectedPeriod = useCallback(
    (value: dayjs.Dayjs | null) => {
      setSelectedPeriodState(value);
      onFilterChange?.();
    },
    [onFilterChange]
  );

  // Clears every filter except the free-text search (mobile drawer behaviour)
  const resetFilters = useCallback(() => {
    setFilterSpenderState(undefined);
    setFilterFundState(undefined);
    setFilterTeamState(undefined);
    setSelectedStatusState(undefined);
    setSelectedPeriodState(null);
    onFilterChange?.();
  }, [onFilterChange]);

  const selectedMonth = selectedPeriod ? selectedPeriod.month() + 1 : undefined;
  const selectedYear = selectedPeriod ? selectedPeriod.year() : undefined;

  const activeFilterCount = [
    filterSpender,
    filterFund,
    filterTeam,
    selectedStatus,
    selectedPeriod,
  ].filter((val) => val !== undefined && val !== null).length;

  const summaryQueryParams = {
    month: selectedMonth,
    year: selectedYear,
    spender_id: filterSpender,
    team_id: filterTeam,
    fund_code: filterFund,
  };

  const getExpenseQueryParams = (page: number, pageSize: number) => ({
    month: selectedMonth,
    year: selectedYear,
    status: selectedStatus,
    spender_id: filterSpender,
    team_id: filterTeam,
    fund_code: filterFund,
    search: filterSearch ? filterSearch.trim() : undefined,
    page,
    pageSize,
  });

  return {
    filterSearch,
    filterSpender,
    filterFund,
    filterTeam,
    selectedStatus,
    selectedPeriod,
    setFilterSearch,
    setFilterSpender,
    setFilterFund,
    setFilterTeam,
    setSelectedStatus,
    setSelectedPeriod,
    resetFilters,
    activeFilterCount,
    selectedMonth,
    selectedYear,
    summaryQueryParams,
    getExpenseQueryParams,
  };
};

export type ExpenseFiltersState = ReturnType<typeof useExpenseFilters>;
