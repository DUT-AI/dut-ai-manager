import { DatePicker, Input, Select } from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import type { UserOptionDto } from '@/features/users/types/user.types';
import type { TeamOptionDto } from '@/features/teams/types/team.types';
import type { UseInvoiceFiltersReturn } from './useInvoiceFilters';

const FUND_OPTIONS = [
  { value: 'DUT_AI', label: 'DUT AI (Chính)' },
  { value: 'DUT_MAKER', label: 'DUT Maker (Chia sẻ)' },
];

const STATUS_OPTIONS = [
  { value: 'PENDING', label: 'Chờ thanh toán (PENDING)' },
  { value: 'PAID', label: 'Đã thanh toán (PAID)' },
  { value: 'CANCELLED', label: 'Đã hủy (CANCELLED)' },
  { value: 'EXPIRED', label: 'Hết hạn (EXPIRED)' },
];

/**
 * Shared invoice filter controls (single source used by both the desktop
 * filter bar and the mobile filter drawer). Every change resets pagination.
 */
export const useInvoiceFilterControls = (
  filterState: UseInvoiceFiltersReturn,
  users: UserOptionDto[],
  teams: TeamOptionDto[],
  resetPage: () => void
) => {
  const {
    filters,
    setFilterUser,
    setFilterTeam,
    setFilterFund,
    setFilterStatus,
    setFilterPeriod,
    setFilterSearch,
  } = filterState;

  const fieldLabel = (text: string, compact: boolean) => (
    <div className={`text-xs font-semibold text-gray-500 ${compact ? 'mb-1' : 'mb-1.5'} uppercase tracking-wider`}>
      {text}
    </div>
  );

  const renderSearchInput = (className?: string) => (
    <Input
      placeholder="Tìm mã (VD: DUT...)"
      prefix={<SearchOutlined className="text-gray-400" />}
      allowClear
      value={filters.search}
      onChange={(e) => {
        setFilterSearch(e.target.value);
        resetPage();
      }}
      className={className}
    />
  );

  const fundSelect = (
    <Select
      placeholder="Tất cả quỹ"
      style={{ width: '100%' }}
      allowClear
      value={filters.fund}
      onChange={(value) => {
        setFilterFund(value);
        resetPage();
      }}
    >
      {FUND_OPTIONS.map((opt) => (
        <Select.Option key={opt.value} value={opt.value}>
          {opt.label}
        </Select.Option>
      ))}
    </Select>
  );

  const userSelect = (
    <Select
      showSearch
      placeholder="Tất cả thành viên"
      style={{ width: '100%' }}
      allowClear
      value={filters.user}
      onChange={(value) => {
        setFilterUser(value);
        resetPage();
      }}
      optionFilterProp="children"
    >
      {users.map((u) => (
        <Select.Option key={u.id} value={u.id}>
          {u.name}
        </Select.Option>
      ))}
    </Select>
  );

  const teamSelect = (
    <Select
      showSearch
      placeholder="Tất cả nhóm"
      style={{ width: '100%' }}
      allowClear
      value={filters.team}
      onChange={(value) => {
        setFilterTeam(value);
        resetPage();
      }}
      optionFilterProp="children"
    >
      {teams.map((t) => (
        <Select.Option key={t.id} value={t.id}>
          {t.name || (t as { team_name?: string }).team_name}
        </Select.Option>
      ))}
    </Select>
  );

  const statusSelect = (
    <Select
      placeholder="Tất cả trạng thái"
      style={{ width: '100%' }}
      allowClear
      value={filters.status}
      onChange={(value) => {
        setFilterStatus(value);
        resetPage();
      }}
    >
      {STATUS_OPTIONS.map((opt) => (
        <Select.Option key={opt.value} value={opt.value}>
          {opt.label}
        </Select.Option>
      ))}
    </Select>
  );

  const periodPicker = (
    <DatePicker
      picker="month"
      format="MM/YYYY"
      placeholder="Tất cả các kỳ"
      style={{ width: '100%' }}
      allowClear
      value={filters.period}
      onChange={(value) => {
        setFilterPeriod(value);
        resetPage();
      }}
    />
  );

  return {
    fieldLabel,
    renderSearchInput,
    fundSelect,
    userSelect,
    teamSelect,
    statusSelect,
    periodPicker,
  };
};
