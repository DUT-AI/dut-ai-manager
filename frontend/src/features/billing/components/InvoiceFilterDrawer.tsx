import { Button, Drawer } from 'antd';
import type { UserOptionDto } from '@/features/users/types/user.types';
import type { TeamOptionDto } from '@/features/teams/types/team.types';
import type { UseInvoiceFiltersReturn } from '../hooks/useInvoiceFilters';
import { useInvoiceFilterControls } from '../hooks/useInvoiceFilterControls';

interface InvoiceFilterDrawerProps {
  filterState: UseInvoiceFiltersReturn;
  users: UserOptionDto[];
  teams: TeamOptionDto[];
  resetPage: () => void;
  isOpen: boolean;
  onClose: () => void;
}

/**
 * Mobile filter drawer for the admin billing invoice list.
 */
const InvoiceFilterDrawer = ({
  filterState,
  users,
  teams,
  resetPage,
  isOpen,
  onClose,
}: InvoiceFilterDrawerProps) => {
  const { activeFilterCount, resetFilters } = filterState;
  const {
    fieldLabel,
    fundSelect,
    userSelect,
    teamSelect,
    statusSelect,
    periodPicker,
  } = useInvoiceFilterControls(filterState, users, teams, resetPage);

  const handleReset = () => {
    resetFilters();
    resetPage();
  };

  return (
    <Drawer
      title={
        <div className="flex items-center justify-between">
          <span className="font-semibold text-gray-800">Bộ lọc hóa đơn</span>
          {activeFilterCount > 0 && (
            <Button
              type="link"
              size="small"
              onClick={handleReset}
              className="text-xs text-rose-600 p-0"
            >
              Đặt lại ({activeFilterCount})
            </Button>
          )}
        </div>
      }
      placement="bottom"
      height="auto"
      open={isOpen}
      onClose={onClose}
      className="rounded-t-2xl"
      footer={
        <div className="flex gap-2 p-1">
          <Button block onClick={handleReset}>
            Thiết lập lại
          </Button>
          <Button
            type="primary"
            block
            onClick={onClose}
          >
            Áp dụng
          </Button>
        </div>
      }
    >
      <div className="space-y-3.5 py-1">
        <div>
          {fieldLabel('Quỹ / Tổ chức', true)}
          {fundSelect}
        </div>

        <div>
          {fieldLabel('Thành viên', true)}
          {userSelect}
        </div>

        <div>
          {fieldLabel('Nhóm', true)}
          {teamSelect}
        </div>

        <div>
          {fieldLabel('Trạng thái', true)}
          {statusSelect}
        </div>

        <div>
          {fieldLabel('Kỳ hóa đơn', true)}
          {periodPicker}
        </div>
      </div>
    </Drawer>
  );
};

export default InvoiceFilterDrawer;
