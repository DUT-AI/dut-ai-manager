import type { Schema } from '@/types/api';

export type UserRef = Schema<'UserRefDto'>;

export type PermissionRequestCreate = Schema<'PermissionRequestSubmitRequest'>;
export type PermissionRequestUpdate = Partial<PermissionRequestCreate>;

// Aliases for legacy code
export type PermissionCreate = PermissionRequestCreate;
export type PermissionUpdate = PermissionRequestUpdate;

export const BonusPointType = {
  CLUB_ACTIVITY: 'CLUB_ACTIVITY', // Điểm cộng hoạt động CLB / Lab
  OTHER: 'OTHER',                 // Điểm cộng khác (sinh hoạt, khen thưởng,...)
} as const;
export type BonusPointType = (typeof BonusPointType)[keyof typeof BonusPointType];

export const BONUS_POINT_TYPE_LABELS: Record<string, { label: string; color: string }> = {
  CLUB_ACTIVITY: {
    label: 'Hoạt động CLB',
    color: 'blue',
  },
  OTHER: {
    label: 'Điểm cộng khác',
    color: 'purple',
  },
};

export type BonusPointCreate = Schema<'BonusAwardCreate'>;
export type BonusPointUpdate = Schema<'BonusReverseRequest'>;
export type BonusAwardStatus = 'ACTIVE' | 'REVERSED';
export type BonusPointResponse = Schema<'BonusLedgerEntryDto'> & {
  is_reversed?: boolean;
  reversal_reason?: string | null;
  reversed_at?: string | null;
};
export type BonusPointBalance = Schema<'UserBonusBalanceDto'>;

export type ViolationCreate = Schema<'ViolationChargeCreateSchema'>;
export type ViolationUpdate = Partial<ViolationCreate>;
export type ViolationResponse = Schema<'ViolationLedgerEntryDto'>;
export type ViolationWaiveRequest = Schema<'ViolationWaiveSchema'>;
export type BulkWaiveRequest = Schema<'BulkWaiveSchema'>;
export type ViolationBalance = Schema<'UserViolationBalanceDto'>;

export type PermissionRequestResponse = Schema<'PermissionRequestSummaryDto'>;
export type PermissionRequestDetailResponse = Schema<'PermissionRequestDetailDto'> & {
  user?: Schema<'UserSummaryDto'> | null;
  decided_by_user?: Schema<'UserSummaryDto'> | null;
  cancelled_by_user?: Schema<'UserSummaryDto'> | null;
  homework?: Schema<'HomeworkSummaryDto'> | null;
  meeting?: Schema<'MeetingSummaryDto'> | null;
  old_meeting?: Schema<'MeetingSummaryDto'> | null;
};
export type PermissionRequestApproveRequest = Schema<'PermissionRequestApproveRequest'>;
export type PermissionRequestRejectRequest = Schema<'PermissionRequestRejectRequest'>;
export type PermissionRequestCancelRequest = Schema<'PermissionRequestCancelRequest'>;

export type DailySummaryResponse = Schema<'DailySummaryDto'>;
export type MonthlyStatsResponse = Schema<'MonthlyStatsDto'>;
