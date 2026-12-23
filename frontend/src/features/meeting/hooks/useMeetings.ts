import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { meetingService } from '@/features/meeting/services/meeting.service';
import type {
  BatchCheckInParticipantsPayload,
  MeetingCreate,
  MeetingUpdate,
  UpdateParticipantStatusPayload,
} from '@/features/meeting/types/meeting.types';

// Query Keys
const meetingKeys = {
  all: ['meetings'] as const,
  list: (filters: Record<string, unknown>) =>
    ['meetings', filters] as const,
  byRange: (startDate: string, endDate: string) =>
    ['meetings', 'range', startDate, endDate] as const,
  detail: (id: number) => ['meetings', id] as const,
};

// Queries
export const useMeetings = (filters: {
  page?: number;
  pageSize?: number;
  enabled?: boolean;
} = {}) => {
  const { enabled = true, page = 1, pageSize = 20 } = filters;
  return useQuery({
    queryKey: meetingKeys.list({ page, pageSize }),
    queryFn: async () => {
      const response = await meetingService.getMeetings(page, pageSize);
      return {
        data: response.data ?? [],
        pagination: response.pagination ?? null,
      };
    },
    staleTime: 60 * 1000,
    enabled,
  });
};

export const useMeetingsByDateRange = (startDate: string, endDate: string) => {
  return useQuery({
    queryKey: meetingKeys.byRange(startDate, endDate),
    queryFn: async () => {
      const response = await meetingService.getMeetingsByDateRange(startDate, endDate);
      return response.data ?? [];
    },
    staleTime: 60 * 1000,
    enabled: !!startDate && !!endDate,
  });
};

export const useMeetingDetail = (id: number) => {
  return useQuery({
    queryKey: meetingKeys.detail(id),
    queryFn: async () => {
      const response = await meetingService.getMeetingById(id);
      return response.data;
    },
    staleTime: 60 * 1000,
    enabled: id > 0,
  });
};

// Mutations
export const useCreateMeeting = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: MeetingCreate) => meetingService.createMeeting(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: meetingKeys.all });
    },
  });
};

export const useUpdateMeeting = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ id, data }: { id: number; data: MeetingUpdate }) =>
      meetingService.updateMeeting(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: meetingKeys.all });
    },
  });
};

export const useUpdateParticipantStatus = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ meetingId, userId, payload }: { meetingId: number; userId: number; payload: UpdateParticipantStatusPayload }) =>
      meetingService.updateParticipantStatus(meetingId, userId, payload),
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: meetingKeys.detail(variables.meetingId) });
      queryClient.invalidateQueries({ queryKey: meetingKeys.all });
    },
  });
};

export const useBatchCheckInParticipants = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({
      meetingId,
      payload = {},
    }: {
      meetingId: number;
      payload?: BatchCheckInParticipantsPayload;
    }) => meetingService.batchCheckInParticipants(meetingId, payload),
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({ queryKey: meetingKeys.detail(variables.meetingId) });
      queryClient.invalidateQueries({ queryKey: meetingKeys.all });
    },
  });
};

export const useDeleteMeeting = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (id: number) => meetingService.deleteMeeting(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: meetingKeys.all });
    },
  });
};

export const useMeetingEvaluationSummary = (meetingId: number, enabled: boolean = true) => {
  return useQuery({
    queryKey: ['meetings', meetingId, 'evaluations', 'summary'],
    queryFn: async () => {
      const response = await meetingService.getMeetingEvaluationSummary(meetingId);
      return response.data;
    },
    staleTime: 30 * 1000,
    enabled: meetingId > 0 && enabled,
  });
};

export const useMySubmittedEvaluation = (meetingId: number, enabled: boolean = true) => {
  return useQuery({
    queryKey: ['meetings', meetingId, 'evaluations', 'my-submission'],
    queryFn: async () => {
      const response = await meetingService.getMySubmittedEvaluation(meetingId);
      return response.data;
    },
    staleTime: 30 * 1000,
    enabled: meetingId > 0 && enabled,
  });
};

export const useMeetingOverallEvaluation = (meetingId: number, enabled: boolean = true) => {
  return useQuery({
    queryKey: ['meeting-overall-evaluation', meetingId],
    queryFn: async () => {
      const response = await meetingService.getMeetingOverallEvaluation(meetingId);
      return response.data;
    },
    staleTime: 30 * 1000,
    enabled: meetingId > 0 && enabled,
  });
};

export const useUpcomingMeetingsWithSeats = (fromDate?: string, enabled: boolean = true) => {
  return useQuery({
    queryKey: ['meetings', 'available-seats', fromDate],
    queryFn: async () => {
      const response = await meetingService.getAvailableSeats(fromDate);
      return response.data ?? [];
    },
    staleTime: 30 * 1000,
    enabled,
  });
};


