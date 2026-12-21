import axiosInstance from "../../../services/axiosInstance";
import type { ApiResponse } from "../../../types/api.types";
import type {
  ActivityTrendItem,
  DashboardOverviewResponse,
  DailySummary,
  MonthlyStats,
  ParticipationStats,
  RecalculateMonthlyStatsResult,
  ReportResponse,
  TitleReportItem,
} from "../types/report.types";

export const reportService = {
  getDashboardOverview: async (month: number, year: number): Promise<DashboardOverviewResponse> => {
    const response = await axiosInstance.get<ApiResponse<DashboardOverviewResponse>>('/reports/dashboard-overview', {
      params: { month, year }
    });
    return response.data.data as DashboardOverviewResponse;
  },

  getMonthlyActivityDates: async (month: number, year: number): Promise<string[]> => {
    const response = await axiosInstance.get<ApiResponse<MonthlyStats>>('/reports/monthly-stats', {
      params: { month, year }
    });
    return response.data.data?.activity_dates ?? [];
  },

  getDailySummary: async (date: string): Promise<DailySummary> => {
    const response = await axiosInstance.get<ApiResponse<DailySummary>>('/reports/daily-summary', {
      params: { date }
    });
    return response.data.data as DailySummary;
  },

  getBonusPointReport: async (month?: number, year?: number, keyword?: string, startDate?: string, endDate?: string): Promise<ReportResponse> => {
    const response = await axiosInstance.get<ApiResponse<ReportResponse>>('/reports/bonus-points', {
      params: { month, year, keyword, start_date: startDate, end_date: endDate }
    });
    return response.data.data as ReportResponse;
  },

  getViolationReport: async (month?: number, year?: number, keyword?: string, startDate?: string, endDate?: string): Promise<ReportResponse> => {
    const response = await axiosInstance.get<ApiResponse<ReportResponse>>('/reports/violations', {
      params: { month, year, keyword, start_date: startDate, end_date: endDate }
    });
    return response.data.data as ReportResponse;
  },

  getPermissionRequestsReport: async (month?: number, year?: number, keyword?: string, startDate?: string, endDate?: string): Promise<ReportResponse> => {
    const response = await axiosInstance.get<ApiResponse<ReportResponse>>('/reports/permission-requests', {
      params: { month, year, keyword, start_date: startDate, end_date: endDate }
    });
    return response.data.data as ReportResponse;
  },

  getTitlesReport: async (month: number, year: number): Promise<TitleReportItem[]> => {
    const response = await axiosInstance.get<ApiResponse<TitleReportItem[]>>('/reports/titles', {
      params: { month, year }
    });
    return response.data.data ?? [];
  },

  getParticipationAnalysis: async (userId: number, month: number, year: number): Promise<ParticipationStats | undefined> => {
    const response = await axiosInstance.get<ApiResponse<ParticipationStats[]>>('/reports/participation', {
      params: { month, year, user_id: userId }
    });
    return response.data.data?.[0];
  },

  getParticipationLeaderboard: async (month: number, year: number): Promise<ParticipationStats[]> => {
    const response = await axiosInstance.get<ApiResponse<ParticipationStats[]>>('/reports/participation', {
      params: { month, year }
    });
    return response.data.data ?? [];
  },

  getActivityTrend: async (month: number, year: number, mode: 'week' | 'month' = 'week'): Promise<ActivityTrendItem[]> => {
    const response = await axiosInstance.get<ApiResponse<ActivityTrendItem[]>>('/reports/activity-trend', {
      params: { month, year, mode }
    });
    return response.data.data ?? [];
  },

  recalculateMonthlyStats: async (month: number, year: number): Promise<RecalculateMonthlyStatsResult> => {
    const response = await axiosInstance.post<ApiResponse<RecalculateMonthlyStatsResult>>(
      '/reports/recalculate-monthly-stats',
      null,
      { params: { month, year } }
    );
    return response.data.data as RecalculateMonthlyStatsResult;
  }
};
