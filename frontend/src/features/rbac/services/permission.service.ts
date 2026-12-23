import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse, PaginationMeta } from '@/types/api.types';
import type {
  PermissionCreate,
  PermissionRequestApproveRequest,
  PermissionRequestCancelRequest,
  PermissionRequestDetailResponse,
  PermissionRequestRejectRequest,
  PermissionRequestResponse,
} from '@/features/activity/types/activity.types';

export type PaginatedPermissionList = PermissionRequestResponse[] & {
  pagination?: PaginationMeta | null;
};

export interface PermissionListFilters {
  userId?: number;
  month?: number;
  year?: number;
  category?: string;
  status?: string;
  page?: number;
  pageSize?: number;
}

export const permissionService = {
  subPath: 'permissions',

  async getPermissions(filters?: PermissionListFilters) {
    const response = await axiosInstance.get<ApiResponse<PermissionRequestResponse[]>>(`/${this.subPath}`, {
      params: {
        user_id: filters?.userId,
        month: filters?.month,
        year: filters?.year,
        category: filters?.category,
        status: filters?.status,
        page: filters?.page,
        page_size: filters?.pageSize,
      },
    });
    const items: PaginatedPermissionList = response.data.data ?? [];
    if (response.data.pagination) {
      items.pagination = response.data.pagination;
    }
    return items;
  },

  async getPermissionById(id: number) {
    const response = await axiosInstance.get<ApiResponse<PermissionRequestDetailResponse>>(`/${this.subPath}/${id}`);
    return response.data.data;
  },

  async createPermission(data: PermissionCreate) {
    const response = await axiosInstance.post<ApiResponse<PermissionRequestDetailResponse>>(`/${this.subPath}`, data);
    return response.data;
  },

  async approvePermission(id: number, data: PermissionRequestApproveRequest) {
    const response = await axiosInstance.post<ApiResponse<PermissionRequestDetailResponse>>(
      `/${this.subPath}/${id}/approve`,
      data
    );
    return response.data;
  },

  async rejectPermission(id: number, data: PermissionRequestRejectRequest) {
    const response = await axiosInstance.post<ApiResponse<PermissionRequestDetailResponse>>(
      `/${this.subPath}/${id}/reject`,
      data
    );
    return response.data;
  },

  async cancelPermission(id: number, data: PermissionRequestCancelRequest) {
    const response = await axiosInstance.post<ApiResponse<PermissionRequestDetailResponse>>(
      `/${this.subPath}/${id}/cancel`,
      data
    );
    return response.data;
  },
};
