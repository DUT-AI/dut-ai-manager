import { CheckCircleOutlined, ClockCircleOutlined, FireOutlined, TeamOutlined } from '@ant-design/icons';
import { Skeleton } from 'antd';
import type { Dayjs } from 'dayjs';
import type { ReactNode } from 'react';
import type { ParticipationStats } from '@/features/academic-report/types/report.types';
import { formatHours } from '../utils';
import { MonthActivityCalendar } from './MonthActivityCalendar';

interface ParticipationCardProps {
    month: Dayjs;
    stats: ParticipationStats | undefined;
    isLoading: boolean;
    activeDates: Set<string>;
}

interface MetricProps {
    icon: ReactNode;
    iconClass: string;
    label: string;
    value: string;
    valueClass?: string;
}

const Metric = ({ icon, iconClass, label, value, valueClass = 'text-gray-900' }: MetricProps) => (
    <div className="flex items-center gap-3">
        <span className={`flex h-10 w-10 items-center justify-center rounded-lg text-lg ${iconClass}`}>{icon}</span>
        <div className="flex flex-col">
            <span className="text-[13px] text-gray-500">{label}</span>
            <span className={`text-xl font-bold tabular-nums ${valueClass}`}>{value}</span>
        </div>
    </div>
);

export const ParticipationCard = ({ month, stats, isLoading, activeDates }: ParticipationCardProps) => {
    const hasSessions = !!stats && stats.total_sessions > 0;

    return (
        <section aria-labelledby="participation-heading" className="flex min-w-0 flex-col gap-5 rounded-2xl border border-gray-200 bg-white p-6">
            <h2 id="participation-heading" className="m-0 text-[15px] font-semibold text-gray-900">
                Tham gia sinh hoạt
            </h2>

            {isLoading ? (
                <Skeleton active paragraph={{ rows: 3 }} />
            ) : (
                <div className="flex flex-wrap items-end gap-x-10 gap-y-5">
                    <div className="flex items-center gap-4">
                        <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-50 text-2xl text-indigo-700">
                            <ClockCircleOutlined />
                        </span>
                        <div className="flex flex-col gap-1">
                            <span className="text-[13px] text-gray-500">Thời gian hoạt động</span>
                            <span className="text-4xl leading-none font-bold tabular-nums text-gray-900">
                                {formatHours(stats?.total_hours ?? 0)}
                            </span>
                        </div>
                    </div>
                    <div className="flex flex-wrap gap-x-8 gap-y-4">
                        <Metric
                            icon={<TeamOutlined />}
                            iconClass="bg-blue-50 text-blue-700"
                            label="Số buổi"
                            value={`${stats?.total_sessions ?? 0}`}
                        />
                        <Metric
                            icon={<FireOutlined />}
                            iconClass="bg-orange-50 text-orange-600"
                            label="Chuỗi dài nhất"
                            value={`${stats?.longest_streak ?? 0} buổi`}
                        />
                        <Metric
                            icon={<CheckCircleOutlined />}
                            iconClass="bg-green-50 text-green-700"
                            label="Đúng giờ"
                            value={hasSessions ? `${Math.round(stats.on_time_rate * 100)}%` : '—'}
                            valueClass={hasSessions ? 'text-green-700' : 'text-gray-400'}
                        />
                    </div>
                </div>
            )}

            <MonthActivityCalendar month={month} activeDates={activeDates} />
        </section>
    );
};
