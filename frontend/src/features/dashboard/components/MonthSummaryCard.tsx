import {
    ClockCircleOutlined,
    ExclamationCircleOutlined,
    FileTextOutlined,
    RightOutlined,
    StarOutlined,
} from '@ant-design/icons';
import { Skeleton } from 'antd';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

interface MonthSummaryCardProps {
    bonusPoints: number;
    violations: number;
    permissionRequests: number;
    unsubmittedHomeworks: number;
    isLoading: boolean;
}

interface SummaryRow {
    key: string;
    icon: ReactNode;
    iconClass: string;
    label: string;
    value: number;
    valueClass: string;
    to: string;
}

export const MonthSummaryCard = ({
    bonusPoints,
    violations,
    permissionRequests,
    unsubmittedHomeworks,
    isLoading,
}: MonthSummaryCardProps) => {
    const rows: SummaryRow[] = [
        {
            key: 'bonus',
            icon: <StarOutlined />,
            iconClass: 'bg-amber-50 text-amber-600',
            label: 'Điểm cộng',
            value: bonusPoints,
            valueClass: 'text-gray-900',
            to: '/dashboard/bonus-points',
        },
        {
            key: 'violations',
            icon: <ExclamationCircleOutlined />,
            iconClass: 'bg-red-50 text-red-600',
            label: 'Vi phạm',
            value: violations,
            valueClass: violations > 0 ? 'text-red-700' : 'text-gray-900',
            to: '/dashboard/violations',
        },
        {
            key: 'permissions',
            icon: <FileTextOutlined />,
            iconClass: 'bg-blue-50 text-blue-700',
            label: 'Đơn phép',
            value: permissionRequests,
            valueClass: 'text-gray-900',
            to: '/dashboard/permissions',
        },
        {
            key: 'homeworks',
            icon: <ClockCircleOutlined />,
            iconClass: 'bg-green-50 text-green-700',
            label: 'Bài tập chưa nộp',
            value: unsubmittedHomeworks,
            valueClass: unsubmittedHomeworks > 0 ? 'text-orange-700' : 'text-green-700',
            to: '/dashboard/my-homeworks',
        },
    ];

    return (
        <section aria-labelledby="summary-heading" className="flex min-w-0 flex-col rounded-2xl border border-gray-200 bg-white">
            <h2 id="summary-heading" className="m-0 px-5 pt-5 pb-3 text-[15px] font-semibold text-gray-900">
                Tổng kết tháng
            </h2>

            {isLoading ? (
                <div className="px-5 pb-5"><Skeleton active paragraph={{ rows: 4 }} title={false} /></div>
            ) : (
                <>
                    <ul className="m-0 list-none p-0">
                        {rows.map((row) => (
                            <li key={row.key}>
                                <Link to={row.to} className="block">
                                    <div className="flex items-center gap-3 border-t border-gray-100 px-5 py-3 transition-colors hover:bg-gray-50">
                                        <span className={`flex h-9 w-9 items-center justify-center rounded-lg text-base ${row.iconClass}`}>
                                            {row.icon}
                                        </span>
                                        <span className="flex-1 text-sm text-gray-700">{row.label}</span>
                                        <span className={`text-lg font-bold tabular-nums ${row.valueClass}`}>{row.value}</span>
                                        <span className="text-xs text-gray-400"><RightOutlined /></span>
                                    </div>
                                </Link>
                            </li>
                        ))}
                    </ul>
                    {unsubmittedHomeworks === 0 && (
                        <p className="m-0 flex items-center gap-2 px-5 pt-1 pb-5 text-[13px] text-green-700">
                            Bạn đã nộp đủ bài tập.
                        </p>
                    )}
                </>
            )}
        </section>
    );
};
