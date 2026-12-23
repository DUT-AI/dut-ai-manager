import type { Schema } from '@/types/api';

export type ViolationOwner = Schema<'UserRefDto'>;
export type ViolationChargeStatus = 'ACTIVE' | 'WAIVED';

export type ViolationResponse = Schema<'ViolationLedgerEntryDto'> & {
  is_waived?: boolean;
  waiver_reason?: string | null;
  waived_at?: string | null;
};

export interface ViolationSummary {
  active_violation_count: number;
  total_charges: number;
  total_waivers: number;
  affected_users_count: number;
}

export type ViolationCreate = Schema<'ViolationChargeCreateSchema'>;
export type CreateViolationFormValues = ViolationCreate;

export type ViolationUpdate = Partial<ViolationCreate>;
export type UpdateViolationFormValues = ViolationUpdate;

export type ViolationWaiveRequest = Schema<'ViolationWaiveSchema'>;
export type BulkWaiveRequest = Schema<'BulkWaiveSchema'>;
export type UserViolationBalance = Schema<'UserViolationBalanceDto'>;
