import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse } from '@/types/api.types';
import type {
  BulkWaiveRequest,
  UserViolationBalance,
  ViolationChargeStatus,
  ViolationCreate,
  ViolationResponse,
  ViolationSummary,
  ViolationWaiveRequest,
} from '@/features/violations/types/violation.types';

export interface ViolationListFilters {
  page?: number;
  pageSize?: number;
  userId?: number;
  entryType?: 'CHARGE' | 'WAIVER';
  status?: ViolationChargeStatus;
  month?: number;
  year?: number;
}

export interface ViolationSummaryFilters {
  userId?: number;
  month?: number;
  year?: number;
}

export const violationService = {
  getViolations: async (filters?: ViolationListFilters) => {
    const response = await axiosInstance.get<ApiResponse<ViolationResponse[]>>('/violations', {
      params: {
        page: filters?.page ?? 1,
        page_size: filters?.pageSize ?? 20,
        user_id: filters?.userId,
        entry_type: filters?.entryType,
        status: filters?.status,
        month: filters?.month,
        year: filters?.year,
      },
    });
    return response.data;
  },

  getViolationSummary: async (filters?: ViolationSummaryFilters) => {
    const response = await axiosInstance.get<ApiResponse<ViolationSummary>>('/violations/summary', {
      params: {
        user_id: filters?.userId,
        month: filters?.month,
        year: filters?.year,
      },
    });
    return response.data;
  },

  createViolation: async (data: ViolationCreate) => {
    const response = await axiosInstance.post<ApiResponse<ViolationResponse[]>>('/violations', data);
    return response.data;
  },

  waiveViolation: async (entryId: number, data: ViolationWaiveRequest) => {
    const response = await axiosInstance.post<ApiResponse<ViolationResponse>>(
      `/violations/${entryId}/waive`,
      data
    );
    return response.data;
  },

  bulkWaiveViolations: async (data: BulkWaiveRequest) => {
    const response = await axiosInstance.post<ApiResponse<ViolationResponse[]>>('/violations/bulk-waive', data);
    return response.data;
  },

  getViolationBalance: async (userId: number) => {
    const response = await axiosInstance.get<ApiResponse<UserViolationBalance>>(`/violations/balance/${userId}`);
    return response.data;
  },
};
