import { Select, DatePicker, Button } from 'antd';
import { UserOutlined, CalendarOutlined, WarningOutlined, CheckCircleOutlined } from '@ant-design/icons';
import type { Dayjs } from 'dayjs';
import { useUserOptions } from '@/features/users';
import type { ViolationChargeStatus } from '@/features/violations/types/violation.types';

const { Option } = Select;

interface ViolationFilterProps {
    viewMode?: 'violations' | 'ledger';
    filterUserId: number | undefined;
    setFilterUserId: (id: number | undefined) => void;
    filterDate: Dayjs | null;
    setFilterDate: (date: Dayjs | null) => void;
    filterStatus?: ViolationChargeStatus;
    setFilterStatus?: (status: ViolationChargeStatus | undefined) => void;
    filterEntryType?: 'CHARGE' | 'WAIVER';
    setFilterEntryType?: (entryType: 'CHARGE' | 'WAIVER' | undefined) => void;
}

const ViolationFilter = ({
    viewMode = 'violations',
    filterUserId,
    setFilterUserId,
    filterDate,
    setFilterDate,
    filterStatus,
    setFilterStatus,
    filterEntryType,
    setFilterEntryType,
}: ViolationFilterProps) => {
    const { data: users = [] } = useUserOptions();
    const hasActiveFilter = Boolean(
        filterUserId ||
        filterDate ||
        (viewMode === 'violations' ? filterStatus : filterEntryType)
    );

    return (
        <div className="flex flex-wrap items-center gap-4 mb-6 mx-3 md:mx-0 bg-gray-50/50 p-4 rounded-lg border border-gray-100">
            <div className="flex flex-col gap-1.5 min-w-[200px] w-full md:w-auto">
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1.5">
                    <UserOutlined className="text-red-400" /> Lọc theo thành viên
                </span>
                <Select
                    allowClear
                    showSearch
                    placeholder="Tất cả thành viên"
                    className="w-full"
                    value={filterUserId}
                    onChange={setFilterUserId}
                    optionFilterProp="children"
                    filterOption={(input, option) =>
                        String(option?.children ?? '').toLowerCase().includes(input.toLowerCase())
                    }
                >
                    {users.map(u => (
                        <Option key={u.id} value={u.id}>{u.name}</Option>
                    ))}
                </Select>
            </div>
            <div className="flex flex-col gap-1.5 min-w-[160px] w-full md:w-auto">
                <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1.5">
                    <CalendarOutlined className="text-red-400" /> Lọc theo tháng/năm
                </span>
                <DatePicker
                    picker="month"
                    className="w-full"
                    placeholder="Tất cả thời gian"
                    value={filterDate}
                    onChange={setFilterDate}
                    format="MM/YYYY"
                />
            </div>
            {viewMode === 'violations' && setFilterStatus && (
                <div className="flex flex-col gap-1.5 min-w-[170px] w-full md:w-auto">
                    <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1.5">
                        <CheckCircleOutlined className="text-red-400" /> Trạng thái
                    </span>
                    <Select
                        allowClear
                        placeholder="Tất cả trạng thái"
                        className="w-full"
                        value={filterStatus}
                        onChange={setFilterStatus}
                    >
                        <Option value="ACTIVE">Đang hiệu lực</Option>
                        <Option value="WAIVED">Đã gỡ phạt</Option>
                    </Select>
                </div>
            )}
            {viewMode === 'ledger' && setFilterEntryType && (
                <div className="flex flex-col gap-1.5 min-w-[170px] w-full md:w-auto">
                    <span className="text-xs font-semibold text-gray-500 uppercase tracking-wider flex items-center gap-1.5">
                        <WarningOutlined className="text-red-400" /> Loại ghi nhận
                    </span>
                    <Select
                        allowClear
                        placeholder="Tất cả loại"
                        className="w-full"
                        value={filterEntryType}
                        onChange={setFilterEntryType}
                    >
                        <Option value="CHARGE">Ghi nhận phạt (+1)</Option>
                        <Option value="WAIVER">Gỡ phạt (-1)</Option>
                    </Select>
                </div>
            )}
            {hasActiveFilter && (
                <Button
                    type="link"
                    danger
                    className="md:self-end h-10 px-2"
                    onClick={() => {
                        setFilterUserId(undefined);
                        setFilterDate(null);
                        setFilterStatus?.(undefined);
                        setFilterEntryType?.(undefined);
                    }}
                >
                    Xóa bộ lọc
                </Button>
            )}
        </div>
    );
};

export default ViolationFilter;
