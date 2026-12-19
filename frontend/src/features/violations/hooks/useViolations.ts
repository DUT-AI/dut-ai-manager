import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { violationService } from '@/features/violations/services/violation.service';
import type {
  BulkWaiveRequest,
  ViolationCreate,
  ViolationWaiveRequest,
} from '@/features/violations/types/violation.types';

// Query Keys
const violationKeys = {
  all: ['violations'] as const,
  list: (filters: { page?: number; pageSize?: number; userId?: number; entryType?: 'CHARGE' | 'WAIVER'; month?: number; year?: number }) =>
    ['violations', filters] as const,
  balance: (userId: number) => ['violations', 'balance', userId] as const,
};

// Queries
export const useViolations = (filters: {
  page?: number;
  pageSize?: number;
  userId?: number;
  entryType?: 'CHARGE' | 'WAIVER';
  month?: number;
  year?: number;
  enabled?: boolean;
} = {}) => {
  const { enabled = true, page = 1, pageSize = 20, ...rest } = filters;
  return useQuery({
    queryKey: violationKeys.list({ page, pageSize, ...rest }),
    queryFn: async () => {
      const response = await violationService.getViolations({
        page,
        pageSize,
        userId: rest.userId,
        entryType: rest.entryType,
        month: rest.month,
        year: rest.year,
      });
      return {
        data: response.data ?? [],
        pagination: response.pagination ?? null,
      };
    },
    staleTime: 60 * 1000, // 1 minute
    enabled,
  });
};

export const useViolationBalance = (userId: number | null | undefined, enabled = true) => {
  return useQuery({
    queryKey: userId ? violationKeys.balance(userId) : ['violations', 'balance', 'null'],
    queryFn: async () => {
      if (!userId) return null;
      const response = await violationService.getViolationBalance(userId);
      return response.data;
    },
    staleTime: 60 * 1000,
    enabled: enabled && !!userId,
  });
};

// Mutations
export const useCreateViolation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: ViolationCreate) => violationService.createViolation(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: violationKeys.all });
    },
  });
};

export const useWaiveViolation = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ entryId, data }: { entryId: number; data: ViolationWaiveRequest }) =>
      violationService.waiveViolation(entryId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: violationKeys.all });
    },
  });
};

export const useBulkWaiveViolations = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: BulkWaiveRequest) => violationService.bulkWaiveViolations(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: violationKeys.all });
    },
  });
};
