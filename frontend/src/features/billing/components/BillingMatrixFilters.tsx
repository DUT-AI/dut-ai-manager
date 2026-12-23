import { Badge, Button, DatePicker, Drawer, Form, Select, type FormInstance } from 'antd';
import { FilterOutlined, ReloadOutlined, SearchOutlined } from '@ant-design/icons';
import type { MatrixFilterFormValues, MatrixQueryParams, UseBillingMatrixReturn } from '../hooks/useBillingMatrix';

const { RangePicker } = DatePicker;
const { Option } = Select;

interface BillingMatrixFiltersProps {
  form: FormInstance;
  teams: UseBillingMatrixReturn['teams'];
  filteredUsers: UseBillingMatrixReturn['filteredUsers'];
  queryParams: MatrixQueryParams | null;
  activeFilterCount: number;
  isFilterDrawerOpen: boolean;
  onFinish: (values: MatrixFilterFormValues) => void;
  onOpenFilterDrawer: () => void;
  onCloseFilterDrawer: () => void;
  onReset: () => void;
}

/**
 * Matrix report filter controls: desktop filter form bar, mobile trigger bar
 * and the mobile filter drawer. Both forms share the same form instance.
 */
const BillingMatrixFilters = ({
  form,
  teams,
  filteredUsers,
  queryParams,
  activeFilterCount,
  isFilterDrawerOpen,
  onFinish,
  onOpenFilterDrawer,
  onCloseFilterDrawer,
  onReset,
}: BillingMatrixFiltersProps) => {
  const renderFilterFields = (compact: boolean) => (
    <>
      <Form.Item
        name="fund_code"
        label="Quỹ / Tổ chức"
        className={compact ? 'mb-1' : 'mb-0 min-w-45 flex-1'}
      >
        <Select placeholder="Tất cả quỹ" allowClear>
          <Option value="DUT_AI">DUT AI (Chính)</Option>
          <Option value="DUT_MAKER">DUT Maker (Chia sẻ)</Option>
        </Select>
      </Form.Item>

      <Form.Item
        name="team_id"
        label="Đội nhóm"
        className={compact ? 'mb-1' : 'mb-0 min-w-45 flex-1'}
      >
        <Select placeholder="Tất cả nhóm" allowClear>
          {(teams ?? []).map(t => (
            <Option key={t.id} value={t.id}>{t.team_name}</Option>
          ))}
        </Select>
      </Form.Item>

      <Form.Item
        name="user_ids"
        label="Thành viên"
        className={compact ? 'mb-1' : 'mb-0 min-w-55 flex-1'}
      >
        <Select
          mode="multiple"
          placeholder="Tất cả thành viên"
          allowClear
          maxTagCount="responsive"
        >
          {filteredUsers.map(u => (
            <Option key={u.id} value={u.id}>{u.name}</Option>
          ))}
        </Select>
      </Form.Item>
    </>
  );

  return (
    <>
      {/* Filters Bar - Desktop */}
      <div className="hidden md:block bg-white p-4 rounded-xl border border-gray-100">
        <Form
          form={form}
          layout="vertical"
          onFinish={onFinish}
          className="flex flex-wrap items-end gap-3"
        >
          {renderFilterFields(false)}

          <Form.Item
            name="dateRange"
            label="Kỳ hóa đơn (Khoảng thời gian)"
            rules={[{ required: true, message: 'Vui lòng chọn kỳ hóa đơn' }]}
            className="mb-0 min-w-60 flex-1"
          >
            <RangePicker picker="month" format="MM/YYYY" className="w-full" placeholder={['Tháng bắt đầu', 'Tháng kết thúc']} />
          </Form.Item>

          <div className="flex items-end mb-0">
            <Button type="primary" htmlType="submit" icon={<SearchOutlined />} className="h-8">
              Xem báo cáo
            </Button>
          </div>
        </Form>
      </div>

      {/* Quick Filter Trigger Bar - Mobile */}
      <div className="md:hidden flex items-center justify-between bg-white p-3 rounded-xl border border-gray-100 shadow-xs">
        <div className="flex items-center gap-2 text-xs text-gray-600 truncate mr-2">
          <FilterOutlined className="text-indigo-600" />
          <span className="truncate">
            {queryParams ? `Kỳ: ${queryParams.start_month}/${queryParams.start_year} - ${queryParams.end_month}/${queryParams.end_year}` : 'Chưa chọn kỳ báo cáo'}
          </span>
        </div>
        <Badge count={activeFilterCount} size="small" offset={[-2, 2]}>
          <Button 
            type="primary" 
            ghost
            size="small"
            icon={<FilterOutlined />} 
            onClick={onOpenFilterDrawer}
            className="border-indigo-600 text-indigo-600"
          >
            Bộ lọc
          </Button>
        </Badge>
      </div>

      {/* Mobile Drawer Filter */}
      <Drawer
        title={
          <div className="flex items-center gap-2 font-semibold text-slate-800">
            <FilterOutlined /> Bộ lọc báo cáo tổng hợp
          </div>
        }
        placement="bottom"
        height="auto"
        open={isFilterDrawerOpen}
        onClose={onCloseFilterDrawer}
        styles={{ body: { paddingBottom: 24 } }}
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={onFinish}
          className="flex flex-col gap-3"
        >
          {renderFilterFields(true)}

          <div>
            <div className="text-xs font-semibold text-gray-700 mb-1.5 uppercase tracking-wider">
              Kỳ hóa đơn (Khoảng thời gian) <span className="text-rose-500">*</span>
            </div>
            <div className="grid grid-cols-2 gap-2 mb-3">
              <Form.Item
                name="startDate"
                className="mb-0"
                rules={[{ required: true, message: 'Chọn tháng bắt đầu' }]}
              >
                <DatePicker
                  picker="month"
                  format="MM/YYYY"
                  placeholder="Từ tháng"
                  className="w-full"
                />
              </Form.Item>
              <Form.Item
                name="endDate"
                className="mb-0"
                rules={[{ required: true, message: 'Chọn tháng kết thúc' }]}
              >
                <DatePicker
                  picker="month"
                  format="MM/YYYY"
                  placeholder="Đến tháng"
                  className="w-full"
                />
              </Form.Item>
            </div>
          </div>

          <div className="flex gap-2 pt-2 border-t border-gray-100">
            <Button
              className="flex-1"
              icon={<ReloadOutlined />}
              onClick={onReset}
            >
              Đặt lại
            </Button>
            <Button
              type="primary"
              htmlType="submit"
              icon={<SearchOutlined />}
              className="flex-1"
            >
              Xem báo cáo
            </Button>
          </div>
        </Form>
      </Drawer>
    </>
  );
};

export default BillingMatrixFilters;
