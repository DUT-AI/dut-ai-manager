import { ExpenseStatus, type ExpenseInvoice } from '../types/expense.types';
import { useDeleteExpense, useUpdateExpenseStatus } from './useExpense';

/**
 * Row-level expense actions (toggle paid/unpaid, delete).
 * Success / error `message` feedback lives in the mutation hooks themselves.
 */
export const useExpenseActions = () => {
  const updateStatusMutation = useUpdateExpenseStatus();
  const deleteExpenseMutation = useDeleteExpense();

  const handleToggleStatus = async (record: ExpenseInvoice) => {
    const nextStatus = record.status === ExpenseStatus.PAID ? ExpenseStatus.UNPAID : ExpenseStatus.PAID;
    await updateStatusMutation.mutateAsync({
      id: record.id,
      status: nextStatus,
    });
  };

  const handleDelete = async (id: string) => {
    await deleteExpenseMutation.mutateAsync(id);
  };

  return {
    updateStatusMutation,
    deleteExpenseMutation,
    handleToggleStatus,
    handleDelete,
    isStatusUpdating: updateStatusMutation.isPending,
  };
};
