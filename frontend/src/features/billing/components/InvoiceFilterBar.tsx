import { Badge, Button, Col, Row } from 'antd';
import { FilterOutlined } from '@ant-design/icons';
import type { UserOptionDto } from '@/features/users/types/user.types';
import type { TeamOptionDto } from '@/features/teams/types/team.types';
import type { UseInvoiceFiltersReturn } from '../hooks/useInvoiceFilters';
import { useInvoiceFilterControls } from '../hooks/useInvoiceFilterControls';

interface InvoiceFilterBarProps {
  filterState: UseInvoiceFiltersReturn;
  users: UserOptionDto[];
  teams: TeamOptionDto[];
  resetPage: () => void;
  onOpenFilterDrawer: () => void;
}

/**
 * Invoice filter controls for the admin billing list:
 * desktop inline filter bar and mobile quick search with filter trigger.
 * The mobile drawer lives in InvoiceFilterDrawer.
 */
const InvoiceFilterBar = ({
  filterState,
  users,
  teams,
  resetPage,
  onOpenFilterDrawer,
}: InvoiceFilterBarProps) => {
  const { activeFilterCount } = filterState;
  const {
    fieldLabel,
    renderSearchInput,
    fundSelect,
    userSelect,
    teamSelect,
    statusSelect,
    periodPicker,
  } = useInvoiceFilterControls(filterState, users, teams, resetPage);

  return (
    <>
      {/* Filters Bar - Desktop */}
      <div className="hidden md:block mb-4">
        <Row gutter={[12, 12]} align="middle" className="bg-gray-50/50 p-4 rounded-xl border border-gray-100">
          <Col xs={24} sm={12} md={8} lg={4}>
            {fieldLabel('Mã hóa đơn', false)}
            {renderSearchInput()}
          </Col>

          <Col xs={24} sm={12} md={8} lg={4}>
            {fieldLabel('Thành viên', false)}
            {userSelect}
          </Col>

          <Col xs={24} sm={12} md={8} lg={4}>
            {fieldLabel('Quỹ / Tổ chức', false)}
            {fundSelect}
          </Col>

          <Col xs={24} sm={12} md={8} lg={4}>
            {fieldLabel('Nhóm', false)}
            {teamSelect}
          </Col>

          <Col xs={24} sm={12} md={8} lg={4}>
            {fieldLabel('Trạng thái', false)}
            {statusSelect}
          </Col>

          <Col xs={24} sm={12} md={8} lg={4}>
            {fieldLabel('Kỳ hóa đơn', false)}
            {periodPicker}
          </Col>
        </Row>
      </div>

      {/* Quick Search & Filter Trigger - Mobile */}
      <div className="md:hidden flex items-center gap-2 mb-3">
        {renderSearchInput('flex-1 rounded-lg')}
        <Badge count={activeFilterCount} size="small" offset={[-2, 2]}>
          <Button
            icon={<FilterOutlined />}
            onClick={onOpenFilterDrawer}
            className={`rounded-lg flex items-center gap-1 ${
              activeFilterCount > 0 ? 'border-blue-500 text-blue-600 bg-blue-50/50' : ''
            }`}
          >
            Lọc
          </Button>
        </Badge>
      </div>
    </>
  );
};

export default InvoiceFilterBar;
