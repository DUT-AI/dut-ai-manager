import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse } from '@/types/api.types';
import type {
  LoginRequest,
  TokenResponse,
  ChangePasswordRequest,
  UserReponseMe,
} from '@/features/auth/types/auth.types';

export const authService = {
  login: async (data: LoginRequest): Promise<ApiResponse<TokenResponse>> => {
    const response = await axiosInstance.post<ApiResponse<TokenResponse>>('/auth/login', data);
    return response.data;
  },

  logout: async (): Promise<ApiResponse<boolean>> => {
    const response = await axiosInstance.post<ApiResponse<boolean>>('/auth/logout');
    return response.data;
  },

  getMe: async (): Promise<ApiResponse<UserReponseMe>> => {
    const response = await axiosInstance.get<ApiResponse<UserReponseMe>>('/auth/me');
    return response.data;
  },

  changePassword: async (data: ChangePasswordRequest): Promise<ApiResponse<boolean>> => {
    const response = await axiosInstance.post<ApiResponse<boolean>>('/auth/change-password', data);
    return response.data;
  },

  refresh: async (refreshToken: string): Promise<ApiResponse<TokenResponse>> => {
    const response = await axiosInstance.post<ApiResponse<TokenResponse>>('/auth/refresh', {
      refresh_token: refreshToken,
    });
    return response.data;
  },

  forgotPassword: async (email: string): Promise<ApiResponse<boolean>> => {
    const response = await axiosInstance.post<ApiResponse<boolean>>('/auth/forgot-password', { email });
    return response.data;
  },
};
