import type { Schema } from '@/types/api';

export const InvoiceItemType = {
  VIOLATION: 'VIOLATION',
  FUND: 'FUND',
  DINING: 'DINING',
  OTHER: 'OTHER',
} as const;
export type InvoiceItemType = Schema<'InvoiceItemType'>;

export const InvoiceStatus = {
  PENDING: 'PENDING',
  PAID: 'PAID',
  CANCELLED: 'CANCELLED',
  EXPIRED: 'EXPIRED',
} as const;
export type InvoiceStatus = Schema<'InvoiceStatus'>;

export const FundCode = {
  DUT_AI: 'DUT_AI',
  DUT_MAKER: 'DUT_MAKER',
} as const;
export type FundCode = (typeof FundCode)[keyof typeof FundCode];

// OpenAPI Generated Schemas
export type InvoiceItem = Schema<'InvoiceItemDto'>;
export type Invoice = Schema<'InvoiceResponseDto'>;
export type InvoiceCreate = Schema<'InvoiceCreate'>;
export type InvoiceUpdate = Schema<'InvoiceUpdate'>;
export type InvoiceStatusUpdate = Schema<'InvoiceStatusUpdate'>;
export type MonthlyInvoiceCreate = Schema<'MonthlyInvoiceCreate'>;
export type MonthlyInvoiceItemPreview = Schema<'MonthlyInvoiceItemPreviewDto'>;
export type MonthlyInvoicePreviewResponse = Schema<'MonthlyInvoicePreviewDto'>;
export type BillingSummary = Schema<'BillingSummaryDto'>;

// Form Values
export interface CreateInvoiceFormValues {
  user_ids: number[];
  user_id?: number;
  fund_code?: string;
  team_id?: number | null;
  billing_period: string;
  description?: string | null;
  items: Array<{
    item_type: InvoiceItemType;
    amount: number;
    note?: string | null;
    reference_id?: number | null;
  }>;
}

export interface UpdateInvoiceFormValues {
  fund_code?: string;
  team_id?: number | null;
  status?: InvoiceStatus;
  description?: string | null;
  items?: Array<{
    item_type: InvoiceItemType;
    amount: number;
    note?: string | null;
    reference_id?: number | null;
  }>;
}

export type InvoiceStatusType = InvoiceStatus;
export type BillingSummaryDto = BillingSummary;
