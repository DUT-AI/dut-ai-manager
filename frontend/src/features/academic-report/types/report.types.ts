import type { Schema } from '@/types/api';

export type DashboardOverviewResponse = Schema<'DashboardOverviewDto'>;
export type ReportItem = Schema<'ReportItemDto'>;
export type UserSummaryDto = Schema<'UserSummaryDto'>;
export type ReportResponse = Schema<'ReportResponseDto'>;
export type TitleReportItem = Schema<'TitleReportItemDto'>;
export type ParticipationStats = Schema<'ParticipationReportDto'> & {
  violation_penalty_points?: number;
};
export type ActivityTrendItem = Schema<'ActivityTrendItemDto'>;
export type MonthlyStats = Schema<'MonthlyStatsDto'>;
export type DailySummary = Schema<'DailySummaryDto'>;

export interface RecalculateMonthlyStatsResult {
  month: number;
  year: number;
  processed_users: number;
  title_counts: Record<string, number>;
}
