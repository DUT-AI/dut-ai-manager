import React, { useState } from 'react';
import { Badge, Button, Drawer, Input } from 'antd';
import { FilterOutlined, SearchOutlined } from '@ant-design/icons';
import type { ExpenseFiltersState } from '../hooks/useExpenseFilters';
import type { UserOptionDto } from '@/features/users/types/user.types';
import type { TeamResponse } from '@/features/teams/types/team.types';
import {
  FundFilterSelect,
  PeriodFilterDatePicker,
  SpenderFilterSelect,
  StatusFilterSelect,
  TeamFilterSelect,
} from './ExpenseFilterBar';

const DRAWER_LABEL_CLASS = 'text-xs font-semibold text-gray-500 mb-1 uppercase tracking-wider';

export interface ExpenseFilterDrawerProps {
  filters: ExpenseFiltersState;
  users: readonly UserOptionDto[];
  teams: readonly TeamResponse[];
}

/**
 * Quick Search & Filter Trigger - Mobile, plus the bottom filter Drawer.
 */
export const ExpenseFilterDrawer: React.FC<ExpenseFilterDrawerProps> = ({ filters, users, teams }) => {
  const [isFilterDrawerOpen, setIsFilterDrawerOpen] = useState(false);

  const userOptions = users.map((u) => ({ id: u.id, label: `${u.name} (${u.email})` }));
  const teamOptions = teams.map((t) => ({ id: t.id, label: t.team_name }));
  const { activeFilterCount } = filters;

  return (
    <>
      <div className="md:hidden flex items-center gap-2 mb-3">
        <Input
          placeholder="Tìm theo nội dung..."
          prefix={<SearchOutlined className="text-gray-400" />}
          allowClear
          value={filters.filterSearch}
          onChange={(e) => filters.setFilterSearch(e.target.value)}
          className="flex-1 rounded-lg"
        />
        <Badge count={activeFilterCount} size="small" offset={[-2, 2]}>
          <Button
            icon={<FilterOutlined />}
            onClick={() => setIsFilterDrawerOpen(true)}
            className={`rounded-lg flex items-center gap-1 ${activeFilterCount > 0 ? 'border-rose-500 text-rose-600 bg-rose-50/50' : ''
              }`}
          >
            Lọc
          </Button>
        </Badge>
      </div>

      {/* Mobile Filter Drawer */}
      <Drawer
        title={
          <div className="flex items-center justify-between">
            <span className="font-semibold text-gray-800">Bộ lọc chi tiêu</span>
            {activeFilterCount > 0 && (
              <Button
                type="link"
                size="small"
                onClick={filters.resetFilters}
                className="text-xs text-rose-600 p-0"
              >
                Đặt lại ({activeFilterCount})
              </Button>
            )}
          </div>
        }
        placement="bottom"
        height="auto"
        open={isFilterDrawerOpen}
        onClose={() => setIsFilterDrawerOpen(false)}
        className="rounded-t-2xl"
        footer={
          <div className="flex gap-2 p-1">
            <Button block onClick={filters.resetFilters}>
              Thiết lập lại
            </Button>
            <Button
              type="primary"
              block
              onClick={() => setIsFilterDrawerOpen(false)}
            >
              Áp dụng
            </Button>
          </div>
        }
      >
        <div className="space-y-3.5 py-1">
          <div>
            <div className={DRAWER_LABEL_CLASS}>Quỹ / Tổ chức</div>
            <FundFilterSelect value={filters.filterFund} onChange={filters.setFilterFund} />
          </div>

          <div>
            <div className={DRAWER_LABEL_CLASS}>Người chi</div>
            <SpenderFilterSelect
              value={filters.filterSpender}
              onChange={filters.setFilterSpender}
              options={userOptions}
            />
          </div>

          <div>
            <div className={DRAWER_LABEL_CLASS}>Nhóm</div>
            <TeamFilterSelect
              value={filters.filterTeam}
              onChange={filters.setFilterTeam}
              options={teamOptions}
            />
          </div>

          <div>
            <div className={DRAWER_LABEL_CLASS}>Trạng thái</div>
            <StatusFilterSelect value={filters.selectedStatus} onChange={filters.setSelectedStatus} />
          </div>

          <div>
            <div className={DRAWER_LABEL_CLASS}>Kỳ hóa đơn</div>
            <PeriodFilterDatePicker
              value={filters.selectedPeriod}
              onChange={filters.setSelectedPeriod}
            />
          </div>
        </div>
      </Drawer>
    </>
  );
};

export default ExpenseFilterDrawer;
