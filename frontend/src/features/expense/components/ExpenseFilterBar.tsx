import React from 'react';
import { Col, DatePicker, Input, Row, Select } from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import { ExpenseStatus, type ExpenseStatusType } from '../types/expense.types';
import type { ExpenseFiltersState } from '../hooks/useExpenseFilters';
import type { UserOptionDto } from '@/features/users/types/user.types';
import type { TeamResponse } from '@/features/teams/types/team.types';

interface FilterControlProps<T> {
  value?: T;
  onChange: (value?: T) => void;
}

interface EntityFilterProps<T> extends FilterControlProps<T> {
  options: readonly { id: number; label: string }[];
}

const LABEL_CLASS = 'text-xs font-semibold text-gray-500 mb-1.5 uppercase tracking-wider';

// ---------------------------------------------------------------------------
// Shared filter controls (reused by the desktop bar and the mobile drawer)
// ---------------------------------------------------------------------------

export const FundFilterSelect: React.FC<FilterControlProps<string>> = ({ value, onChange }) => (
  <Select
    placeholder="Tất cả quỹ"
    style={{ width: '100%' }}
    allowClear
    value={value}
    onChange={onChange}
  >
    <Select.Option value="DUT_AI">DUT AI (Chính)</Select.Option>
    <Select.Option value="DUT_MAKER">DUT Maker (Chia sẻ)</Select.Option>
  </Select>
);

export const SpenderFilterSelect: React.FC<EntityFilterProps<number>> = ({ value, onChange, options }) => (
  <Select
    showSearch
    placeholder="Tất cả người chi"
    style={{ width: '100%' }}
    allowClear
    value={value}
    onChange={onChange}
    optionFilterProp="children"
  >
    {options.map((option) => (
      <Select.Option key={option.id} value={option.id}>
        {option.label}
      </Select.Option>
    ))}
  </Select>
);

export const TeamFilterSelect: React.FC<EntityFilterProps<number>> = ({ value, onChange, options }) => (
  <Select
    showSearch
    placeholder="Tất cả nhóm"
    style={{ width: '100%' }}
    allowClear
    value={value}
    onChange={onChange}
    optionFilterProp="children"
  >
    {options.map((option) => (
      <Select.Option key={option.id} value={option.id}>
        {option.label}
      </Select.Option>
    ))}
  </Select>
);

export const StatusFilterSelect: React.FC<FilterControlProps<ExpenseStatusType>> = ({ value, onChange }) => (
  <Select
    placeholder="Tất cả trạng thái"
    style={{ width: '100%' }}
    allowClear
    value={value}
    onChange={onChange}
  >
    <Select.Option value={ExpenseStatus.UNPAID}>Chưa trả (UNPAID)</Select.Option>
    <Select.Option value={ExpenseStatus.PAID}>Đã trả (PAID)</Select.Option>
  </Select>
);

export const PeriodFilterDatePicker: React.FC<{
  value: dayjs.Dayjs | null;
  onChange: (value: dayjs.Dayjs | null) => void;
}> = ({ value, onChange }) => (
  <DatePicker
    picker="month"
    format="MM/YYYY"
    placeholder="Tất cả các kỳ"
    style={{ width: '100%' }}
    allowClear
    value={value}
    onChange={onChange}
  />
);

// ---------------------------------------------------------------------------
// Filters Bar - Desktop
// ---------------------------------------------------------------------------

export interface ExpenseFilterBarProps {
  filters: ExpenseFiltersState;
  users: readonly UserOptionDto[];
  teams: readonly TeamResponse[];
}

export const ExpenseFilterBar: React.FC<ExpenseFilterBarProps> = ({ filters, users, teams }) => {
  const userOptions = users.map((u) => ({ id: u.id, label: `${u.name} (${u.email})` }));
  const teamOptions = teams.map((t) => ({ id: t.id, label: t.team_name }));

  return (
    <div className="hidden md:block mb-4">
      <Row gutter={[12, 12]} align="middle" className="bg-gray-50/50 p-4 rounded-xl border border-gray-100">
        <Col xs={24} sm={12} md={8} lg={4}>
          <div className={LABEL_CLASS}>Nội dung chi</div>
          <Input
            placeholder="Tìm nội dung, ghi chú..."
            prefix={<SearchOutlined className="text-gray-400" />}
            allowClear
            value={filters.filterSearch}
            onChange={(e) => filters.setFilterSearch(e.target.value)}
          />
        </Col>

        <Col xs={24} sm={12} md={8} lg={4}>
          <div className={LABEL_CLASS}>Người chi</div>
          <SpenderFilterSelect
            value={filters.filterSpender}
            onChange={filters.setFilterSpender}
            options={userOptions}
          />
        </Col>

        <Col xs={24} sm={12} md={8} lg={4}>
          <div className={LABEL_CLASS}>Quỹ / Tổ chức</div>
          <FundFilterSelect value={filters.filterFund} onChange={filters.setFilterFund} />
        </Col>

        <Col xs={24} sm={12} md={8} lg={4}>
          <div className={LABEL_CLASS}>Nhóm</div>
          <TeamFilterSelect
            value={filters.filterTeam}
            onChange={filters.setFilterTeam}
            options={teamOptions}
          />
        </Col>

        <Col xs={24} sm={12} md={8} lg={4}>
          <div className={LABEL_CLASS}>Trạng thái</div>
          <StatusFilterSelect value={filters.selectedStatus} onChange={filters.setSelectedStatus} />
        </Col>

        <Col xs={24} sm={12} md={8} lg={4}>
          <div className={LABEL_CLASS}>Kỳ hóa đơn</div>
          <PeriodFilterDatePicker
            value={filters.selectedPeriod}
            onChange={filters.setSelectedPeriod}
          />
        </Col>
      </Row>
    </div>
  );
};

export default ExpenseFilterBar;
