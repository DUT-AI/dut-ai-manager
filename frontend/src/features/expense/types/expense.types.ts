import type { Schema } from '@/types/api';

export const ExpenseStatus = {
  UNPAID: 'UNPAID',
  PAID: 'PAID',
} as const;

export type ExpenseStatusType = Schema<'ExpenseStatus'>;

export type ExpenseSpender = Schema<'ExpenseSpenderDto'>;
export type ExpenseTeam = Schema<'ExpenseTeamDto'>;
export type ExpenseInvoice = Schema<'ExpenseResponseDto'>;
export type CreateExpenseDto = Schema<'ExpenseInvoiceCreate'>;
export type UpdateExpenseDto = Schema<'ExpenseInvoiceUpdate'>;
export type ExpenseInvoiceStatusUpdate = Schema<'ExpenseInvoiceStatusUpdate'>;
export type ExpenseSummary = Schema<'ExpenseSummaryResponseDto'>;

export type CreateExpenseFormValues = CreateExpenseDto;
export type UpdateExpenseFormValues = UpdateExpenseDto;
