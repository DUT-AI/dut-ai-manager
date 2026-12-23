import { ClockCircleOutlined, ExclamationCircleOutlined, FileTextOutlined } from "@ant-design/icons";
import { useQuery } from "@tanstack/react-query";
import { Alert, Button } from "antd";
import dayjs from "dayjs";
import { useMemo, useState } from "react";
import {
    AttentionSection,
    MonthSummaryCard,
    MonthSwitcher,
    ParticipationCard,
    type AttentionItem,
} from "../features/dashboard/components";
import { reportService } from "../features/academic-report/services/report.service";
import type { DashboardOverviewResponse } from "../features/academic-report/types/report.types";
import { useAuth } from "../features/auth/context/authContextState";
import { CATEGORY_LABELS } from "../features/rbac/components/permissions/constants";
import {
    FestiveGreetingBadge,
    PeekingReindeerOverlay,
    useSeasonalTheme,
} from "../features/seasonal-theme";

const buildAttentionItems = (data: DashboardOverviewResponse): AttentionItem[] => {
    const items: AttentionItem[] = [];
    const violations = data.violations ?? [];
    const unsubmittedHomeworks = data.unsubmitted_homeworks ?? [];
    const permissionRequests = data.permission_requests ?? [];

    if (violations.length > 0) {
        const latest = [...violations].sort((a, b) => dayjs(b.occurred_at).valueOf() - dayjs(a.occurred_at).valueOf())[0];
        items.push({
            key: "violations",
            icon: <ExclamationCircleOutlined />,
            title: `${violations.length} vi phạm trong tháng`,
            description: `Mới nhất: ${latest.reason} · ${dayjs(latest.occurred_at).format("DD/MM")}`,
            tone: "danger",
            to: "/dashboard/violations",
        });
    }

    if (unsubmittedHomeworks.length > 0) {
        const now = dayjs();
        const overdue = unsubmittedHomeworks.filter((hw) => {
            if (!hw.assignee_deadline) return false;
            return dayjs(hw.assignee_deadline).isBefore(now);
        }).length;
        items.push({
            key: "homeworks",
            icon: <ClockCircleOutlined />,
            title: `${unsubmittedHomeworks.length} bài tập chưa nộp`,
            description: overdue > 0 ? `${overdue} bài đã quá hạn` : "Chưa có bài nào quá hạn",
            tone: "warning",
            to: "/dashboard/my-homeworks",
        });
    }

    if (permissionRequests.length > 0) {
        const latest = [...permissionRequests].sort(
            (a, b) => dayjs(b.created_at).valueOf() - dayjs(a.created_at).valueOf()
        )[0];
        const category = CATEGORY_LABELS[latest.category.toLowerCase()] ?? latest.category;
        items.push({
            key: "permissions",
            icon: <FileTextOutlined />,
            title: `${permissionRequests.length} đơn phép`,
            description: `Mới nhất: ${category} · ${dayjs(latest.start_time ?? latest.created_at).format("DD/MM")}`,
            tone: "info",
            to: "/dashboard/permissions",
        });
    }

    return items;
};

const HomePage = () => {
    const { user } = useAuth();
    const { isChristmasActive } = useSeasonalTheme();
    const [month, setMonth] = useState(() => dayjs().startOf("month"));

    const overviewQuery = useQuery({
        queryKey: ["dashboard-overview", month.month(), month.year()],
        queryFn: () => reportService.getDashboardOverview(month.month() + 1, month.year()),
    });

    const participationQuery = useQuery({
        queryKey: ["participation-analysis", user?.id, month.month(), month.year()],
        queryFn: () => reportService.getParticipationAnalysis(user!.id, month.month() + 1, month.year()),
        enabled: !!user?.id,
    });

    const data = overviewQuery.data;
    const attentionItems = useMemo(() => (data ? buildAttentionItems(data) : []), [data]);
    const activeDates = useMemo(
        () => new Set((data?.meetings ?? []).map((meeting) => dayjs(meeting.start_time).format("YYYY-MM-DD"))),
        [data]
    );

    const monthLabel = `Tháng ${month.format("MM/YYYY")}`;
    const subtitle = overviewQuery.isSuccess
        ? attentionItems.length > 0
            ? `${monthLabel} · bạn có ${attentionItems.length} mục cần xem`
            : `${monthLabel} · không có mục nào cần xem`
        : monthLabel;

    const monthSummaryCard = (
        <MonthSummaryCard
            bonusPoints={data?.bonus_points?.length ?? 0}
            violations={data?.violations?.length ?? 0}
            permissionRequests={data?.permission_requests?.length ?? 0}
            unsubmittedHomeworks={data?.unsubmitted_homeworks?.length ?? 0}
            isLoading={!overviewQuery.isSuccess}
        />
    );

    return (
        <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-6 md:px-6 md:py-8">
            <div className="flex flex-col items-start justify-between gap-4 md:flex-row md:items-end">
                <div className="flex flex-col gap-1">
                    <h1 className="m-0 flex items-center gap-2 flex-wrap text-2xl font-bold text-gray-900">
                        <span>
                            Xin chào, <span className="text-indigo-700">{user?.name}</span>
                        </span>
                        {isChristmasActive && <FestiveGreetingBadge />}
                    </h1>
                    <p className="m-0 text-sm text-gray-500">{subtitle}</p>
                </div>
                <MonthSwitcher value={month} onChange={setMonth} />
            </div>

            {(overviewQuery.isError || participationQuery.isError) && (
                <Alert
                    type="error"
                    showIcon
                    message="Không tải được dữ liệu tổng quan."
                    action={
                        <Button
                            size="small"
                            onClick={() => {
                                overviewQuery.refetch();
                                participationQuery.refetch();
                            }}
                        >
                            Thử lại
                        </Button>
                    }
                />
            )}

            <AttentionSection items={attentionItems} isLoading={!overviewQuery.isSuccess} />

            <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-3">
                <div className="lg:col-span-2">
                    <ParticipationCard
                        month={month}
                        stats={participationQuery.data}
                        isLoading={!participationQuery.isSuccess}
                        activeDates={activeDates}
                    />
                </div>
                {isChristmasActive ? (
                    <PeekingReindeerOverlay>{monthSummaryCard}</PeekingReindeerOverlay>
                ) : (
                    monthSummaryCard
                )}
            </div>
        </div>
    );
};

export default HomePage;
