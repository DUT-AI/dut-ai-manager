import { Form, message } from 'antd';
import dayjs from 'dayjs';
import {
  useCreateInvoice,
  useUpdateInvoice,
  useUpdateInvoiceStatus,
  useDeleteInvoice,
} from './useBilling';
import { getErrorMessage } from '../utils/getErrorMessage';
import { InvoiceStatus } from '@/features/billing/types/billing.types';
import type {
  CreateInvoiceFormValues,
  InvoiceCreate,
  UpdateInvoiceFormValues,
} from '@/features/billing/types/billing.types';
import type { UseInvoiceModalsReturn } from './useInvoiceModals';

export interface CreateInvoiceModalValues
  extends Omit<CreateInvoiceFormValues, 'billing_period'> {
  billing_period?: string | dayjs.Dayjs | null;
}

/**
 * Invoice mutation handlers (create / update / update status / delete)
 * with antd `message` feedback, plus the create/update form instances.
 */
export const useInvoiceActions = (modals: UseInvoiceModalsReturn) => {
  const createInvoice = useCreateInvoice();
  const updateInvoice = useUpdateInvoice();
  const updateInvoiceStatus = useUpdateInvoiceStatus();
  const deleteInvoice = useDeleteInvoice();

  const [form] = Form.useForm();
  const [updateForm] = Form.useForm();

  const handleCreate = async (values: CreateInvoiceModalValues) => {
    try {
      const userIds: number[] = values.user_ids || (values.user_id ? [values.user_id] : []);
      const billingPeriod =
        typeof values.billing_period === 'string'
          ? values.billing_period
          : values.billing_period
            ? values.billing_period.startOf('month').format('YYYY-MM-DD')
            : '';
      const payload: InvoiceCreate = {
        user_ids: userIds,
        fund_code: values.fund_code || 'DUT_AI',
        team_id: values.team_id || undefined,
        description: values.description,
        billing_period: billingPeriod,
        items: values.items.map((item) => ({
          item_type: item.item_type,
          amount: item.amount,
          note: item.note
        }))
      };

      await createInvoice.mutateAsync(payload);
      message.success(`Tạo thành công ${userIds.length} hóa đơn`);
      modals.closeCreateModal();
      form.resetFields();
    } catch (error: unknown) {
      message.error(getErrorMessage(error, 'Tạo hóa đơn thất bại'));
    }
  };

  const handleUpdate = async (values: UpdateInvoiceFormValues) => {
    if (!modals.selectedInvoiceId) return;
    try {
      await updateInvoice.mutateAsync({ id: modals.selectedInvoiceId, data: values });
      message.success('Cập nhật hóa đơn thành công');
      modals.dismissUpdateModal();
      updateForm.resetFields();
    } catch (error: unknown) {
      message.error(getErrorMessage(error, 'Cập nhật thất bại'));
    }
  };

  const handleUpdateStatus = async (id: number, nextStatus: InvoiceStatus) => {
    try {
      await updateInvoiceStatus.mutateAsync({ id, status: nextStatus });
      message.success(
        `Đã chuyển trạng thái hóa đơn sang ${nextStatus === InvoiceStatus.PAID ? 'Đã thanh toán (PAID)' : 'Chờ thanh toán (PENDING)'
        }`
      );
    } catch (error: unknown) {
      message.error(getErrorMessage(error, 'Cập nhật trạng thái thất bại'));
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await deleteInvoice.mutateAsync(id);
      message.success('Xóa hóa đơn thành công');
    } catch (error: unknown) {
      message.error(getErrorMessage(error, 'Xóa thất bại'));
    }
  };

  return {
    form,
    updateForm,
    createInvoice,
    updateInvoice,
    updateInvoiceStatus,
    deleteInvoice,
    handleCreate,
    handleUpdate,
    handleUpdateStatus,
    handleDelete,
  };
};

export type UseInvoiceActionsReturn = ReturnType<typeof useInvoiceActions>;
