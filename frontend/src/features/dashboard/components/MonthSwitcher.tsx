import { LeftOutlined, RightOutlined } from '@ant-design/icons';
import dayjs, { type Dayjs } from 'dayjs';

interface MonthSwitcherProps {
    value: Dayjs;
    onChange: (value: Dayjs) => void;
}

const navButtonClass =
    'flex h-10 w-11 items-center justify-center rounded-lg text-gray-700 transition-colors hover:bg-gray-100 disabled:cursor-not-allowed disabled:text-gray-300 disabled:hover:bg-transparent cursor-pointer';

export const MonthSwitcher = ({ value, onChange }: MonthSwitcherProps) => {
    const isCurrentMonth = value.isSame(dayjs(), 'month');

    return (
        <div className="flex items-center gap-1 rounded-xl border border-gray-200 bg-white p-0.5 shadow-xs">
            <button
                type="button"
                aria-label="Tháng trước"
                className={navButtonClass}
                onClick={() => onChange(value.subtract(1, 'month'))}
            >
                <LeftOutlined />
            </button>
            <span className="min-w-28 text-center text-sm font-semibold text-gray-800">
                Tháng {value.format('MM/YYYY')}
            </span>
            <button
                type="button"
                aria-label="Tháng sau"
                className={navButtonClass}
                disabled={isCurrentMonth}
                onClick={() => onChange(value.add(1, 'month'))}
            >
                <RightOutlined />
            </button>
        </div>
    );
};
