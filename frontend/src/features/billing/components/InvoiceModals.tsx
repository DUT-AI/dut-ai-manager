import { useInvoiceDetail } from '../hooks/useBilling';
import type { UseInvoiceModalsReturn } from '../hooks/useInvoiceModals';
import type { UseInvoiceActionsReturn } from '../hooks/useInvoiceActions';
import type { UserOptionDto } from '@/features/users/types/user.types';
import CreateInvoiceModal from './CreateInvoiceModal';
import UpdateInvoiceModal from './UpdateInvoiceModal';
import InvoiceDetailModal from './InvoiceDetailModal';
import CreateMonthlyInvoiceModal from './CreateMonthlyInvoiceModal';

interface InvoiceModalsProps {
  modals: UseInvoiceModalsReturn;
  actions: UseInvoiceActionsReturn;
  users: UserOptionDto[];
  isMobile: boolean;
}

/**
 * The create / update / detail / monthly invoice modals, wired to the
 * invoice modal state and mutation handlers.
 */
const InvoiceModals = ({ modals, actions, users, isMobile }: InvoiceModalsProps) => {
  const { data: detail } = useInvoiceDetail(modals.selectedInvoiceId || 0, modals.isDetailModalOpen);

  return (
    <>
      <CreateInvoiceModal
        isOpen={modals.isCreateModalOpen}
        onCancel={modals.closeCreateModal}
        onFinish={actions.handleCreate}
        loading={actions.createInvoice.isPending}
        form={actions.form}
      />

      <UpdateInvoiceModal
        isOpen={modals.isUpdateModalOpen}
        onCancel={modals.closeUpdateModal}
        onFinish={actions.handleUpdate}
        loading={actions.updateInvoice.isPending}
        invoice={modals.selectedInvoice}
        form={actions.updateForm}
      />

      <InvoiceDetailModal
        isOpen={modals.isDetailModalOpen}
        onClose={modals.closeDetailModal}
        detail={detail}
        users={users}
        isMobile={isMobile}
      />

      <CreateMonthlyInvoiceModal
        open={modals.isMonthlyModalOpen}
        onCancel={modals.closeMonthlyModal}
        onSuccess={() => { }}
      />
    </>
  );
};

export default InvoiceModals;
