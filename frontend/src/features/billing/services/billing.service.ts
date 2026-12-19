import axiosInstance from "../../../services/axiosInstance";
import type {
  BillingSummary,
  Invoice,
  InvoiceCreate,
  InvoiceStatusUpdate,
  InvoiceUpdate,
  MonthlyInvoiceCreate,
  MonthlyInvoicePreviewResponse,
  UpdateInvoiceFormValues
} from "../types/billing.types";
import type { ApiResponse } from "../../../types/api.types";

const billingService = {
  getMyInvoices: async () => {
    const response = await axiosInstance.get<ApiResponse<Invoice[]>>("/billing/me");
    return response.data;
  },

  getAllInvoices: async (
    filters?: { user_id?: number; team_id?: number; fund_code?: string; status?: string; billing_period?: string; search?: string },
    page: number = 1,
    pageSize: number = 20
  ) => {
    const apiParams: Record<string, unknown> = {
      page,
      page_size: pageSize,
    };

    if (filters) {
      if (filters.user_id !== undefined) apiParams.user_id = filters.user_id;
      if (filters.team_id !== undefined) apiParams.team_id = filters.team_id;
      if (filters.fund_code !== undefined) apiParams.fund_code = filters.fund_code;
      if (filters.status !== undefined) apiParams.bill_status = filters.status;
      if (filters.billing_period !== undefined) apiParams.billing_period = filters.billing_period;
      if (filters.search !== undefined && filters.search.trim()) apiParams.search = filters.search.trim();
    }

    const response = await axiosInstance.get<ApiResponse<Invoice[]>>("/billing", {
      params: apiParams
    });
    return response.data;
  },

  getMatrixReport: async (params: { start_month: number, start_year: number, end_month: number, end_year: number, user_ids?: number[] }) => {
    const response = await axiosInstance.get<ApiResponse<Invoice[]>>("/billing/report/matrix", {
      params
    });
    return response.data;
  },

  getBillingSummary: async (filters?: { user_id?: number; team_id?: number; fund_code?: string; billing_period?: string }) => {
    const response = await axiosInstance.get<ApiResponse<BillingSummary>>("/billing/summary", {
      params: filters
    });
    return response.data;
  },

  getInvoiceDetails: async (id: number) => {
    const response = await axiosInstance.get<ApiResponse<Invoice>>(`/billing/${id}`);
    return response.data;
  },

  createInvoice: async (data: InvoiceCreate) => {
    const response = await axiosInstance.post<ApiResponse<Invoice[]>>("/billing", data);
    return response.data;
  },

  updateInvoice: async (invoiceId: number, data: UpdateInvoiceFormValues | InvoiceUpdate) => {
    const response = await axiosInstance.put<ApiResponse<Invoice>>(`/billing/${invoiceId}`, data);
    return response.data;
  },

  updateInvoiceStatus: async (invoiceId: number, status: InvoiceStatusUpdate["status"]) => {
    const response = await axiosInstance.patch<ApiResponse<Invoice>>(`/billing/${invoiceId}/status`, {
      status
    } satisfies InvoiceStatusUpdate);
    return response.data;
  },

  createMonthlyInvoices: async (data: MonthlyInvoiceCreate) => {
    const response = await axiosInstance.post<ApiResponse<MonthlyInvoicePreviewResponse | Invoice[]>>("/billing/generate", data);
    return response.data;
  },

  deleteInvoice: async (id: number) => {
    const response = await axiosInstance.delete<ApiResponse<boolean>>(`/billing/${id}`);
    return response.data;
  }
};

export default billingService;
