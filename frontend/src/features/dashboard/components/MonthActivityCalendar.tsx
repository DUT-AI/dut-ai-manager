import type { Dayjs } from 'dayjs';

interface MonthActivityCalendarProps {
    month: Dayjs;
    /** Dates (YYYY-MM-DD, local time) of meetings the user is a participant of (not necessarily checked in). */
    activeDates: Set<string>;
}

const WEEKDAYS = ['T2', 'T3', 'T4', 'T5', 'T6', 'T7', 'CN'];

export const MonthActivityCalendar = ({ month, activeDates }: MonthActivityCalendarProps) => {
    const firstDay = month.startOf('month');
    // dayjs: 0 = Sunday; shift so the week starts on Monday.
    const leadingBlanks = (firstDay.day() + 6) % 7;
    const days = Array.from({ length: month.daysInMonth() }, (_, i) => firstDay.add(i, 'day'));

    return (
        <div className="flex flex-col gap-2">
            <div className="grid grid-cols-7 gap-1.5">
                {WEEKDAYS.map((weekday) => (
                    <span key={weekday} className="text-center text-xs font-semibold text-gray-500">
                        {weekday}
                    </span>
                ))}
            </div>
            <div className="grid grid-cols-7 gap-1.5">
                {Array.from({ length: leadingBlanks }, (_, i) => (
                    <span key={`blank-${i}`} aria-hidden="true" />
                ))}
                {days.map((day) => {
                    const isActive = activeDates.has(day.format('YYYY-MM-DD'));
                    return (
                        <span
                            key={day.date()}
                            aria-label={`Ngày ${day.format('DD/MM')}${isActive ? ', có buổi sinh hoạt' : ''}`}
                            className={`flex h-10 items-center justify-center rounded-lg text-[13px] ${
                                isActive ? 'bg-indigo-700 font-semibold text-white' : 'bg-gray-100 text-gray-700'
                            }`}
                        >
                            {day.date()}
                        </span>
                    );
                })}
            </div>
            <div className="flex flex-wrap gap-4 pt-1 text-xs text-gray-500">
                <span className="flex items-center gap-1.5">
                    <span className="h-3 w-3 rounded-sm bg-indigo-700" aria-hidden="true" />
                    Có buổi sinh hoạt
                </span>
                <span className="flex items-center gap-1.5">
                    <span className="h-3 w-3 rounded-sm bg-gray-100" aria-hidden="true" />
                    Không có
                </span>
            </div>
        </div>
    );
};
