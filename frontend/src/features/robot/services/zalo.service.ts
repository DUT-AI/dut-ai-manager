import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse } from '@/types/api.types';
import type { Schema } from '@/types/api';

export type ZaloLoginUrlResponse = Schema<'ZaloLoginUrlResponse'>;
export type ZaloBindCodeResponse = Schema<'ZaloBindCodeResponse'>;
export type ZaloProfileDto = Schema<'ZaloProfileDto'>;

export const zaloService = {
  /**
   * Get Zalo Login URL for OAuth flow
   */
  getLoginUrl: async () => {
    const response = await axiosInstance.get<ApiResponse<ZaloLoginUrlResponse>>('/zalo/login-url');
    return response.data;
  },

  /**
   * Generate new Bind Code for Zalo Bot Webhook
   */
  getBotBindCode: async () => {
    const response = await axiosInstance.get<ApiResponse<ZaloBindCodeResponse>>('/zalo/bot/generate-bind-code');
    return response.data;
  },

  /**
   * Bind user's Zalo account using oauth code
   * @param oauth_code The code received from Zalo Login callback
   * @param code_verifier The PKCE verifier generated before
   */
  bindZaloAccount: async (oauth_code: string, code_verifier: string) => {
    const response = await axiosInstance.post<ApiResponse<ZaloProfileDto>>('/zalo/bind', {
      oauth_code,
      code_verifier
    });
    return response.data;
  },
};
