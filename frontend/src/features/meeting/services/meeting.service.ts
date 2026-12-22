import axiosInstance from '../../../services/axiosInstance';
import type { ApiResponse } from '@/types/api.types';
import type {
  BatchCheckInParticipantsPayload,
  MeetingCreate,
  MeetingUpdate,
  MeetingResponse,
  MeetingDetailResponse,
  ParticipantResponse,
  UpdateParticipantStatusPayload,
  MeetingSeatAvailabilityDto,
} from '@/features/meeting/types/meeting.types';

export const meetingService = {
  subPath: 'meetings',

  async getMeetings(page: number = 1, pageSize: number = 20) {
    const response = await axiosInstance.get<ApiResponse<MeetingResponse[]>>(`/${this.subPath}`, {
      params: { page, page_size: pageSize }
    });
    return response.data;
  },

  async getMeetingsByDateRange(startDate: string, endDate: string) {
    const pageSize = 100;
    let page = 1;
    const allMeetings: MeetingResponse[] = [];
    let lastResponse: ApiResponse<MeetingResponse[]> | null = null;

    while (true) {
      const response = await axiosInstance.get<ApiResponse<MeetingResponse[]>>(`/${this.subPath}`, {
        params: { start_date: startDate, end_date: endDate, page, page_size: pageSize }
      });
      lastResponse = response.data;
      const items = response.data.data ?? [];
      allMeetings.push(...items);

      const pagination = response.data.pagination;
      if (!pagination?.has_next || items.length === 0) break;
      page += 1;
    }

    const baseResponse: ApiResponse<MeetingResponse[]> = lastResponse ?? {
      is_success: true,
      status_code: 200,
      data: allMeetings,
      message: 'Lấy danh sách buổi sinh hoạt thành công',
    };

    return { ...baseResponse, data: allMeetings };
  },

  async getMeetingById(id: number) {
    const response = await axiosInstance.get<ApiResponse<MeetingDetailResponse>>(`/${this.subPath}/${id}`);
    return response.data;
  },

  async createMeeting(data: MeetingCreate) {
    const response = await axiosInstance.post<ApiResponse<MeetingResponse>>(`/${this.subPath}`, data);
    return response.data;
  },

  async checkIn(
    meetingId: number,
    userIds: number[],
    image: File,
    clientTime?: string,
    clientEventId?: string
  ) {
    const formData = new FormData();
    userIds.forEach((userId) => formData.append('user_ids', String(userId)));
    formData.append('image', image);
    if (clientTime) formData.append('client_time', clientTime);
    if (clientEventId) formData.append('client_event_id', clientEventId);

    const response = await axiosInstance.post<ApiResponse<ParticipantResponse[]>>(
      `/${this.subPath}/${meetingId}/check-in`,
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      }
    );
    return response.data;
  },

  async updateMeeting(id: number, data: MeetingUpdate) {
    const response = await axiosInstance.put<ApiResponse<MeetingResponse>>(`/${this.subPath}/${id}`, data);
    return response.data;
  },

  async updateParticipantStatus(meetingId: number, userId: number, payload: UpdateParticipantStatusPayload) {
    const response = await axiosInstance.put<ApiResponse<ParticipantResponse>>(
      `/${this.subPath}/${meetingId}/participants/${userId}/status`,
      payload
    );
    return response.data;
  },

  async batchCheckInParticipants(
    meetingId: number,
    payload: BatchCheckInParticipantsPayload = {}
  ) {
    const response = await axiosInstance.post<ApiResponse<ParticipantResponse[]>>(
      `/${this.subPath}/${meetingId}/participants/batch-check-in`,
      payload
    );
    return response.data;
  },

  async deleteMeeting(id: number) {
    const response = await axiosInstance.delete<ApiResponse<boolean>>(`/${this.subPath}/${id}`);
    return response.data;
  },

  async submitMeetingOverallEvaluation(meetingId: number, payload: import('@/features/meeting/types/meeting.types').SubmitMeetingOverallEvaluationPayload) {
    const response = await axiosInstance.post<ApiResponse<import('@/features/meeting/types/meeting.types').MeetingOverallEvaluationResponse>>(
      `/${this.subPath}/${meetingId}/evaluations/overall`,
      payload
    );
    return response.data;
  },

  async getMeetingOverallEvaluation(meetingId: number) {
    const response = await axiosInstance.get<ApiResponse<import('@/features/meeting/types/meeting.types').MeetingOverallEvaluationResponse | null>>(
      `/${this.subPath}/${meetingId}/evaluations/overall`
    );
    return response.data;
  },

  async submitTraineeEvaluation(meetingId: number, payload: import('@/features/meeting/types/meeting.types').TraineeSubmitEvaluationPayload) {
    const response = await axiosInstance.post<ApiResponse<import('@/features/meeting/types/meeting.types').EvaluationResponse>>(
      `/${this.subPath}/${meetingId}/evaluations/trainee`,
      payload
    );
    return response.data;
  },

  async getMeetingEvaluationSummary(meetingId: number) {
    const response = await axiosInstance.get<ApiResponse<import('@/features/meeting/types/meeting.types').MeetingEvaluationSummary>>(
      `/${this.subPath}/${meetingId}/evaluations/summary`
    );
    return response.data;
  },

  async getMySubmittedEvaluation(meetingId: number) {
    const response = await axiosInstance.get<ApiResponse<import('@/features/meeting/types/meeting.types').EvaluationResponse | null>>(
      `/${this.subPath}/${meetingId}/evaluations/my-submission`
    );
    return response.data;
  },

  async getAvailableSeats(fromDate?: string) {
    const response = await axiosInstance.get<ApiResponse<MeetingSeatAvailabilityDto[]>>(
      `/${this.subPath}/available-seats`,
      { params: fromDate ? { from_date: fromDate } : undefined }
    );
    return response.data;
  }
};

