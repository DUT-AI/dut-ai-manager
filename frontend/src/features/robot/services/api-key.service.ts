import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse } from '@/types/api.types';
import type { Schema } from '@/types/api';

export type RoleApiKey = Schema<'RoleApiKeyResponse'>;
export type RoleApiKeySecret = Schema<'RoleApiKeySecret'>;

export interface CreateApiKeyDto {
    name: string;
    role_id: number;
}

export const apiKeyService = {
    create: async (data: CreateApiKeyDto): Promise<ApiResponse<RoleApiKeySecret>> => {
        const response = await axiosInstance.post<ApiResponse<RoleApiKeySecret>>(
            `/rbac/roles/${data.role_id}/api-keys`,
            { name: data.name }
        );
        return response.data;
    },

    getByRole: async (roleId: number): Promise<ApiResponse<RoleApiKey[]>> => {
        const response = await axiosInstance.get<ApiResponse<RoleApiKey[]>>(`/rbac/roles/${roleId}/api-keys`);
        return response.data;
    },

    revoke: async (keyId: number): Promise<ApiResponse<boolean>> => {
        const response = await axiosInstance.delete<ApiResponse<boolean>>(`/rbac/api-keys/${keyId}`);
        return response.data;
    },
};
