import type { Schema } from '@/types/api';

export type ViolationOwner = Schema<'UserRefDto'>;
export type ViolationResponse = Schema<'ViolationLedgerEntryDto'>;

export type ViolationCreate = Schema<'ViolationChargeCreateSchema'>;
export type CreateViolationFormValues = ViolationCreate;

export type ViolationUpdate = Partial<ViolationCreate>;
export type UpdateViolationFormValues = ViolationUpdate;

export type ViolationWaiveRequest = Schema<'ViolationWaiveSchema'>;
export type BulkWaiveRequest = Schema<'BulkWaiveSchema'>;
export type UserViolationBalance = Schema<'UserViolationBalanceDto'>;
