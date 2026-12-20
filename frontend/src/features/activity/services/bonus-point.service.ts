import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse } from '@/types/api.types';
import type {
  BonusAwardStatus,
  BonusPointBalance,
  BonusPointCreate,
  BonusPointResponse,
  BonusPointUpdate,
} from '@/features/activity/types/activity.types';

export interface BonusPointListFilters {
  userId?: number;
  entryType?: 'AWARD' | 'REVERSAL';
  status?: BonusAwardStatus;
  month?: number;
  year?: number;
  page?: number;
  pageSize?: number;
}

export const bonusPointService = {
  subPath: 'bonus-points',

  async getBonusPoints(filters?: BonusPointListFilters) {
    const response = await axiosInstance.get<ApiResponse<BonusPointResponse[]>>(`/${this.subPath}`, {
      params: {
        user_id: filters?.userId,
        entry_type: filters?.entryType,
        status: filters?.status,
        month: filters?.month,
        year: filters?.year,
        page: filters?.page ?? 1,
        page_size: filters?.pageSize ?? 20,
      },
    });
    return response.data;
  },

  async createBonusPoint(data: BonusPointCreate) {
    const response = await axiosInstance.post<ApiResponse<BonusPointResponse[]>>(`/${this.subPath}`, data);
    return response.data;
  },

  async reverseBonusPoint(entryId: number, data: BonusPointUpdate) {
    const response = await axiosInstance.post<ApiResponse<BonusPointResponse>>(
      `/${this.subPath}/${entryId}/reverse`,
      data
    );
    return response.data;
  },

  async getBonusBalance(userId: number) {
    const response = await axiosInstance.get<ApiResponse<BonusPointBalance>>(`/${this.subPath}/balance/${userId}`);
    return response.data;
  },
};
