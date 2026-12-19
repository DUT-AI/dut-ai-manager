import { useState } from 'react';
import type { Invoice } from '@/features/billing/types/billing.types';

/**
 * Open/close state for every modal & drawer on the admin billing page,
 * plus the currently selected invoice (id and object).
 */
export const useInvoiceModals = () => {
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isUpdateModalOpen, setIsUpdateModalOpen] = useState(false);
  const [isMonthlyModalOpen, setIsMonthlyModalOpen] = useState(false);
  const [isDetailModalOpen, setIsDetailModalOpen] = useState(false);
  const [isFilterDrawerOpen, setIsFilterDrawerOpen] = useState(false);
  const [isSummaryModalOpen, setIsSummaryModalOpen] = useState(false);
  const [selectedInvoiceId, setSelectedInvoiceId] = useState<number | null>(null);
  const [selectedInvoice, setSelectedInvoice] = useState<Invoice | null>(null);

  const openCreateModal = () => setIsCreateModalOpen(true);
  const closeCreateModal = () => setIsCreateModalOpen(false);

  const openMonthlyModal = () => setIsMonthlyModalOpen(true);
  const closeMonthlyModal = () => setIsMonthlyModalOpen(false);

  const openFilterDrawer = () => setIsFilterDrawerOpen(true);
  const closeFilterDrawer = () => setIsFilterDrawerOpen(false);

  const openSummaryModal = () => setIsSummaryModalOpen(true);
  const closeSummaryModal = () => setIsSummaryModalOpen(false);

  const openDetailModal = (id: number) => {
    setSelectedInvoiceId(id);
    setIsDetailModalOpen(true);
  };

  const closeDetailModal = () => {
    setIsDetailModalOpen(false);
    setSelectedInvoiceId(null);
  };

  const openUpdateModal = (invoice: Invoice) => {
    setSelectedInvoiceId(invoice.id);
    setSelectedInvoice(invoice);
    setIsUpdateModalOpen(true);
  };

  // Cancel semantics: hide modal and drop the selected invoice.
  const closeUpdateModal = () => {
    setIsUpdateModalOpen(false);
    setSelectedInvoiceId(null);
    setSelectedInvoice(null);
  };

  // Success semantics: only hide the modal, keep the selection untouched.
  const dismissUpdateModal = () => setIsUpdateModalOpen(false);

  return {
    isCreateModalOpen,
    isUpdateModalOpen,
    isMonthlyModalOpen,
    isDetailModalOpen,
    isFilterDrawerOpen,
    isSummaryModalOpen,
    selectedInvoiceId,
    selectedInvoice,
    openCreateModal,
    closeCreateModal,
    openMonthlyModal,
    closeMonthlyModal,
    openFilterDrawer,
    closeFilterDrawer,
    openSummaryModal,
    closeSummaryModal,
    openDetailModal,
    closeDetailModal,
    openUpdateModal,
    closeUpdateModal,
    dismissUpdateModal,
  };
};

export type UseInvoiceModalsReturn = ReturnType<typeof useInvoiceModals>;
