import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { apiKeyService, type CreateApiKeyDto } from '../services/api-key.service';
import { message } from 'antd';

const getApiKeyErrorMessage = (error: unknown, fallback: string): string => {
    if (typeof error === 'object' && error !== null) {
        const errorObj = error as { response?: { data?: { message?: unknown } } };
        const msg = errorObj.response?.data?.message;
        if (typeof msg === 'string' && msg) {
            return msg;
        }
    }
    return fallback;
};

export const useRoleApiKeys = (roleId: number | null) => {
    return useQuery({
        queryKey: ['roleApiKeys', roleId],
        queryFn: () => apiKeyService.getByRole(roleId!),
        enabled: !!roleId,
        select: (data) => data.data // Extract data from ApiResponse
    });
};

export const useCreateApiKey = () => {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: (data: CreateApiKeyDto) => apiKeyService.create(data),
        onSuccess: (_, variables) => {
            queryClient.invalidateQueries({ queryKey: ['roleApiKeys', variables.role_id] });
            message.success('API Key created successfully');
        },
        onError: (error: unknown) => {
            message.error(getApiKeyErrorMessage(error, 'Failed to create API Key'));
        }
    });
};

export const useRevokeApiKey = () => {
    const queryClient = useQueryClient();
    return useMutation({
        mutationFn: (keyId: number) => apiKeyService.revoke(keyId),
        onSuccess: () => {
            // We need to invalidate, but we don't know roleId here easily unless passed.
            // Invalidating all 'roleApiKeys' is safe enough or we can refetch active query.
            queryClient.invalidateQueries({ queryKey: ['roleApiKeys'] });
            message.success('API Key revoked successfully');
        },
        onError: (error: unknown) => {
            message.error(getApiKeyErrorMessage(error, 'Failed to revoke API Key'));
        }
    });
};
