import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { bonusPointService } from '@/features/activity/services/bonus-point.service';
import type {
  BonusAwardStatus,
  BonusPointCreate,
  BonusPointUpdate,
  BonusPointResponse,
} from '@/features/activity/types/activity.types';
import type { PaginationMeta } from '@/types/api.types';

// Query Keys
const bonusPointKeys = {
  all: ['bonusPoints'] as const,
  list: (filters: {
    userId?: number;
    entryType?: 'AWARD' | 'REVERSAL';
    status?: BonusAwardStatus;
    month?: number;
    year?: number;
    page?: number;
    pageSize?: number;
  }) => ['bonusPoints', filters] as const,
  balance: (userId: number) => ['bonusPoints', 'balance', userId] as const,
};

// Queries
export const useBonusPoints = (filters: {
  userId?: number;
  entryType?: 'AWARD' | 'REVERSAL';
  status?: BonusAwardStatus;
  month?: number;
  year?: number;
  page?: number;
  pageSize?: number;
  enabled?: boolean;
} = {}) => {
  const { enabled = true, page = 1, pageSize = 20, ...rest } = filters;
  return useQuery({
    queryKey: bonusPointKeys.list({ ...rest, page, pageSize }),
    queryFn: async () => {
      const response = await bonusPointService.getBonusPoints({
        userId: rest.userId,
        entryType: rest.entryType,
        status: rest.status,
        month: rest.month,
        year: rest.year,
        page,
        pageSize,
      });
      const items = response?.data ?? [];
      const result = [...items] as BonusPointResponse[] & {
        data: BonusPointResponse[];
        pagination: PaginationMeta | null;
      };
      result.data = items;
      result.pagination = response?.pagination ?? null;
      return result;
    },
    staleTime: 60 * 1000, // 1 minute
    enabled,
  });
};

export const useBonusBalance = (userId: number | null | undefined, enabled = true) => {
  return useQuery({
    queryKey: userId ? bonusPointKeys.balance(userId) : ['bonusPoints', 'balance', 'null'],
    queryFn: async () => {
      if (!userId) return null;
      const response = await bonusPointService.getBonusBalance(userId);
      return response.data;
    },
    staleTime: 60 * 1000,
    enabled: enabled && !!userId,
  });
};

// Mutations
export const useCreateBonusPoint = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: BonusPointCreate) => bonusPointService.createBonusPoint(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: bonusPointKeys.all });
    },
  });
};

export const useReverseBonusPoint = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ entryId, data }: { entryId: number; data: BonusPointUpdate }) =>
      bonusPointService.reverseBonusPoint(entryId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: bonusPointKeys.all });
    },
  });
};
