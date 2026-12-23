import type { Schema } from '@/types/api';

export type DutyStatus = 'PENDING' | 'AWAITING_APPROVAL' | 'COMPLETED' | 'REJECTED' | 'VIOLATED' | 'CANCELLED';

export type DutyChecklistItem = Schema<'DutyChecklistItem'> & {
  assignee_name?: string | null;
  rejection_reason?: string | null;
};

export type DutyResponse = Schema<'DutyResponse'>;
export type DutyScheduleSummaryDto = Schema<'DutyScheduleSummaryDto'>;
export type DutyCreate = Schema<'DutyCreate'>;
export type DutyUpdate = Schema<'DutyUpdate'>;
export type ToggleDutyScheduleRequest = Schema<'ToggleDutyScheduleRequest'>;
export type RejectDutyRequest = Schema<'RejectDutyRequest'>;
export type UpdateDutyRequest = DutyUpdate;
export type BatchCreateDutyRequest = DutyCreate;

export interface TeamCandidateMember {
  id: number;
  name: string;
  email?: string | null;
  avatar_url?: string | null;
  served?: boolean;
}

export interface DutyCandidatesResponse {
  team_id: number;
  team_name: string;
  current_round: number;
  total_members: number;
  all_members: TeamCandidateMember[];
  available_members: TeamCandidateMember[];
}

export interface WeeklyDutyClassDto {
  team_id: number | number[];
  team_name: string;
  team_names?: string[];
  day_of_week: number;
  day_name: string;
  duty_date: string;
  start_time?: string | null;
  end_time?: string | null;
  is_time_conflict?: boolean;
  conflict_message?: string | null;
  has_meeting?: boolean;
  meeting_id: number | null;
  meeting_title: string | null;
  meeting_time?: string | null;
  is_scheduled: boolean;
  duty_id: number | null;
  status: DutyStatus | 'NO_MEETING' | 'NOT_SCHEDULED' | null;
  evidence_image_urls: string[];
  note: string | null;
  checklist: DutyChecklistItem[];
  submitted_by_name: string | null;
  rejection_reason?: string | null;
}
