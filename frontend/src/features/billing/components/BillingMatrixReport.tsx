import { useBillingMatrix } from '../hooks/useBillingMatrix';
import BillingMatrixSummary from './BillingMatrixSummary';
import BillingMatrixFilters from './BillingMatrixFilters';
import BillingMatrixTable from './BillingMatrixTable';

const BillingMatrixReport = () => {
  const matrix = useBillingMatrix();

  return (
    <div className="flex flex-col gap-4">
      <BillingMatrixSummary
        incomingTotal={matrix.incomingTotal}
        incomingPaid={matrix.incomingPaid}
        incomingUnpaid={matrix.incomingUnpaid}
        outgoingTotal={matrix.outgoingTotal}
        outgoingPaid={matrix.outgoingPaid}
        outgoingUnpaid={matrix.outgoingUnpaid}
        balanceTotal={matrix.balanceTotal}
        balancePaid={matrix.balancePaid}
        isSummaryModalOpen={matrix.isSummaryModalOpen}
        onOpenSummaryModal={matrix.openSummaryModal}
        onCloseSummaryModal={matrix.closeSummaryModal}
      />

      <BillingMatrixFilters
        form={matrix.form}
        teams={matrix.teams}
        filteredUsers={matrix.filteredUsers}
        queryParams={matrix.queryParams}
        activeFilterCount={matrix.activeFilterCount}
        isFilterDrawerOpen={matrix.isFilterDrawerOpen}
        onFinish={matrix.onFinish}
        onOpenFilterDrawer={matrix.openFilterDrawer}
        onCloseFilterDrawer={matrix.closeFilterDrawer}
        onReset={matrix.resetMatrix}
      />

      <BillingMatrixTable
        queryParams={matrix.queryParams}
        invoices={matrix.invoices}
        users={matrix.users}
        isFetching={matrix.isFetching}
      />
    </div>
  );
};

export default BillingMatrixReport;
