import axiosInstance from '@/services/axiosInstance';
import type { ApiResponse } from '@/types/api.types';
import dayjs from 'dayjs';
import type {
  BatchCreateDutyRequest,
  DutyCandidatesResponse,
  DutyCreate,
  DutyResponse,
  DutyScheduleSummaryDto,
  DutyStatus,
  RejectDutyRequest,
  TeamCandidateMember,
  ToggleDutyScheduleRequest,
  UpdateDutyRequest,
  WeeklyDutyClassDto,
} from '../types/duty.types';
import { teamService } from '@/features/teams/services/team.service';

const WEEK_STATUSES: DutyStatus[] = [
  'PENDING',
  'AWAITING_APPROVAL',
  'REJECTED',
  'COMPLETED',
  'VIOLATED',
  'CANCELLED',
];

const DAY_NAMES = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7'];

const toWeeklyItem = (duty: DutyResponse): WeeklyDutyClassDto => {
  const date = dayjs(duty.duty_date);
  const teamIds = duty.team_ids ?? [];
  const teamNames = duty.team_names ?? [];
  const teamName = duty.team_name ?? teamNames[0] ?? '';
  const timeRange =
    duty.start_time && duty.end_time
      ? `${duty.start_time} - ${duty.end_time}`
      : duty.start_time ?? duty.end_time ?? null;

  return {
    team_id: teamIds.length > 0 ? teamIds : [],
    team_name: teamName,
    team_names: teamNames,
    day_of_week: date.day(),
    day_name: DAY_NAMES[date.day()] ?? date.format('dddd'),
    duty_date: duty.duty_date,
    start_time: duty.start_time ?? null,
    end_time: duty.end_time ?? null,
    is_time_conflict: false,
    conflict_message: null,
    has_meeting: duty.meeting_id !== null && duty.meeting_id !== undefined,
    meeting_id: duty.meeting_id ?? null,
    meeting_title: duty.meeting_title ?? null,
    meeting_time: timeRange,
    is_scheduled: true,
    duty_id: duty.id,
    status: duty.status as DutyStatus,
    evidence_image_urls: duty.evidence_image_urls ?? [],
    note: duty.note ?? null,
    checklist: duty.checklist ?? [],
    submitted_by_name: duty.submitted_by_name ?? duty.submitter_name ?? null,
    rejection_reason: duty.rejection_reason ?? null,
  };
};

export const dutyService = {
  subPath: 'duties',

  async getCandidates(teamId: number) {
    const teamResponse = await teamService.getTeam(teamId);
    const team = teamResponse.data;
    if (!team) {
      return { is_success: false, status_code: 404, data: null, message: 'Team not found' } as ApiResponse<DutyCandidatesResponse>;
    }
    const members: TeamCandidateMember[] = (team.members ?? []).map((member) => ({
      id: member.user_id,
      name: member.user_name,
      email: member.email,
      avatar_url: member.user_avatar_url ?? null,
      served: false,
    }));
    const data: DutyCandidatesResponse = {
      team_id: team.id,
      team_name: team.team_name,
      current_round: 1,
      total_members: members.length,
      all_members: members,
      available_members: members,
    };
    return { ...teamResponse, data } as ApiResponse<DutyCandidatesResponse>;
  },

  async getWeeklySchedule(targetDate?: string) {
    const anchor = targetDate ? dayjs(targetDate) : dayjs();
    const startDate = anchor.startOf('week').format('YYYY-MM-DD');
    const endDate = anchor.endOf('week').format('YYYY-MM-DD');
    const merged: DutyResponse[] = [];
    const seenIds = new Set<number>();

    for (const status of WEEK_STATUSES) {
      const response = await axiosInstance.get<ApiResponse<DutyResponse[]>>(
        `/${this.subPath}`,
        {
          params: {
            start_date: startDate,
            end_date: endDate,
            status,
            page: 1,
            page_size: 100,
          },
        }
      );
      for (const duty of response.data.data ?? []) {
        if (!seenIds.has(duty.id)) {
          seenIds.add(duty.id);
          merged.push(duty);
        }
      }
    }

    return {
      is_success: true,
      status_code: 200,
      message: 'Weekly duty schedule loaded',
      data: merged.map(toWeeklyItem),
    } as ApiResponse<WeeklyDutyClassDto[]>;
  },

  async getDuties(params?: {
    start_date?: string;
    end_date?: string;
    team_id?: number;
    status?: string;
    page?: number;
    page_size?: number;
  }) {
    const response = await axiosInstance.get<ApiResponse<DutyResponse[]>>(
      `/${this.subPath}`,
      { params }
    );
    return response.data;
  },

  async getMyDuties(userId?: number) {
    const response = await axiosInstance.get<ApiResponse<DutyScheduleSummaryDto[]>>(
      `/${this.subPath}/my`,
      { params: userId !== undefined ? { user_id: userId } : undefined }
    );
    return response.data;
  },

  async getActiveDutiesByMeeting(meetingId: number) {
    const response = await axiosInstance.get<ApiResponse<DutyScheduleSummaryDto[]>>(
      `/${this.subPath}/active-by-meeting/${meetingId}`
    );
    return response.data;
  },

  async getDutyById(id: number) {
    const response = await axiosInstance.get<ApiResponse<DutyResponse>>(
      `/${this.subPath}/${id}`
    );
    return response.data;
  },

  async createDuty(data: DutyCreate) {
    const response = await axiosInstance.post<ApiResponse<DutyResponse>>(
      `/${this.subPath}`,
      data
    );
    return response.data;
  },

  async toggleSchedule(data: ToggleDutyScheduleRequest) {
    const response = await axiosInstance.post<ApiResponse<DutyResponse | null>>(
      `/${this.subPath}/toggle-schedule`,
      data
    );
    return response.data;
  },

  async batchCreateDuties(data: BatchCreateDutyRequest) {
    return await this.createDuty(data);
  },

  async submitEvidence(
    dutyId: number,
    formData: FormData
  ) {
    const response = await axiosInstance.post<ApiResponse<DutyResponse>>(
      `/${this.subPath}/${dutyId}/submit`,
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      }
    );
    return response.data;
  },

  async approveDuty(dutyId: number) {
    const response = await axiosInstance.post<ApiResponse<DutyResponse>>(
      `/${this.subPath}/${dutyId}/approve`
    );
    return response.data;
  },

  async rejectDuty(dutyId: number, reason: string) {
    const response = await axiosInstance.post<ApiResponse<DutyResponse>>(
      `/${this.subPath}/${dutyId}/reject`,
      { reason } satisfies RejectDutyRequest
    );
    return response.data;
  },

  async updateDuty(dutyId: number, data: UpdateDutyRequest) {
    const response = await axiosInstance.put<ApiResponse<DutyResponse>>(
      `/${this.subPath}/${dutyId}`,
      data
    );
    return response.data;
  },

  async deleteDuty(dutyId: number) {
    const response = await axiosInstance.delete<ApiResponse<boolean>>(
      `/${this.subPath}/${dutyId}`
    );
    return response.data;
  },

  async restoreDuty(dutyId: number) {
    const response = await axiosInstance.post<ApiResponse<DutyResponse>>(
      `/${this.subPath}/${dutyId}/restore`
    );
    return response.data;
  },
};
