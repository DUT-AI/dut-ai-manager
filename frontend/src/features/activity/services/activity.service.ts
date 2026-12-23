import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse } from '../../../types/api.types';
import type { DailySummaryResponse, MonthlyStatsResponse } from '@/features/activity/types/activity.types';

export const activityService = {
  subPath: 'reports',

  async getDailySummary(date: string) {
    const response = await axiosInstance.get<ApiResponse<DailySummaryResponse>>(`/${this.subPath}/daily-summary`, {
      params: { date }
    });
    return response.data;
  },

  async getMonthlyStats(month: number, year: number) {
    const response = await axiosInstance.get<ApiResponse<MonthlyStatsResponse>>(`/${this.subPath}/monthly-stats`, {
      params: { month, year }
    });
    return response.data;
  }
};
