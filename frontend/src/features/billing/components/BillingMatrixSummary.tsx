import { Button, Card, Col, Modal, Row, Statistic } from 'antd';
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  ExportOutlined,
  ImportOutlined,
  RightOutlined,
  WalletOutlined,
} from '@ant-design/icons';

interface MatrixSummaryTotals {
  incomingTotal: number;
  incomingPaid: number;
  incomingUnpaid: number;
  outgoingTotal: number;
  outgoingPaid: number;
  outgoingUnpaid: number;
  balanceTotal: number;
  balancePaid: number;
}

interface BillingMatrixSummaryProps extends MatrixSummaryTotals {
  isSummaryModalOpen: boolean;
  onOpenSummaryModal: () => void;
  onCloseSummaryModal: () => void;
}

/**
 * Matrix report financial KPIs (Thu / Chi / Số dư đối ứng):
 * desktop stats panel, mobile quick summary card and mobile stats modal.
 */
const BillingMatrixSummary = ({
  incomingTotal,
  incomingPaid,
  incomingUnpaid,
  outgoingTotal,
  outgoingPaid,
  outgoingUnpaid,
  balanceTotal,
  balancePaid,
  isSummaryModalOpen,
  onOpenSummaryModal,
  onCloseSummaryModal,
}: BillingMatrixSummaryProps) => {
  const statsContent = (
    <div className="w-full flex flex-col gap-4">
      {/* Nhóm 1: Hóa đơn nhập vào (Thu) */}
      <div>
        <div className="text-xs font-bold text-emerald-700 uppercase tracking-wider mb-2 flex items-center gap-1.5">
          <ImportOutlined /> Hóa đơn nhập vào (Thu vào Quỹ & Phạt)
        </div>
        <Row gutter={[12, 12]}>
          <Col xs={24} sm={8}>
            <Card size="small" className="shadow-xs border-emerald-100 bg-emerald-50/20">
              <Statistic
                title="Tổng tiền nhập vào"
                value={incomingTotal}
                formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
                styles={{ content: { color: '#047857', fontSize: '18px', fontWeight: 600 } }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={8}>
            <Card size="small" className="shadow-xs border-emerald-100 bg-emerald-50/40">
              <Statistic
                title="Đã thu vào (Đã thanh toán)"
                value={incomingPaid}
                formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
                styles={{ content: { color: '#059669', fontSize: '18px', fontWeight: 600 } }}
                prefix={<CheckCircleOutlined className="text-emerald-500 mr-1.5" />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={8}>
            <Card size="small" className="shadow-xs border-emerald-100 bg-amber-50/30">
              <Statistic
                title="Còn nợ nhập vào (Chưa thu)"
                value={incomingUnpaid}
                formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
                styles={{ content: { color: '#d97706', fontSize: '18px', fontWeight: 600 } }}
                prefix={<ClockCircleOutlined className="text-amber-500 mr-1.5" />}
              />
            </Card>
          </Col>
        </Row>
      </div>

      {/* Nhóm 2: Hóa đơn xuất ra (Chi) */}
      <div>
        <div className="text-xs font-bold text-rose-700 uppercase tracking-wider mb-2 flex items-center gap-1.5">
          <ExportOutlined /> Hóa đơn xuất ra (Chi phí hệ thống)
        </div>
        <Row gutter={[12, 12]}>
          <Col xs={24} sm={8}>
            <Card size="small" className="shadow-xs border-rose-100 bg-rose-50/20">
              <Statistic
                title="Tổng tiền xuất ra"
                value={outgoingTotal}
                formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
                styles={{ content: { color: '#be123c', fontSize: '18px', fontWeight: 600 } }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={8}>
            <Card size="small" className="shadow-xs border-rose-100 bg-rose-50/40">
              <Statistic
                title="Đã chi xuất ra (Đã trả)"
                value={outgoingPaid}
                formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
                styles={{ content: { color: '#e11d48', fontSize: '18px', fontWeight: 600 } }}
                prefix={<CheckCircleOutlined className="text-rose-500 mr-1.5" />}
              />
            </Card>
          </Col>
          <Col xs={24} sm={8}>
            <Card size="small" className="shadow-xs border-rose-100 bg-amber-50/30">
              <Statistic
                title="Còn nợ xuất ra (Chưa chi)"
                value={outgoingUnpaid}
                formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
                styles={{ content: { color: '#d97706', fontSize: '18px', fontWeight: 600 } }}
                prefix={<ClockCircleOutlined className="text-amber-500 mr-1.5" />}
              />
            </Card>
          </Col>
        </Row>
      </div>

      {/* Nhóm 3: Số dư đối ứng (Thu - Chi) */}
      <div>
        <div className="text-xs font-bold text-indigo-700 uppercase tracking-wider mb-2 flex items-center gap-1.5">
          <WalletOutlined /> Số dư đối ứng (Thu - Chi)
        </div>
        <Row gutter={[12, 12]}>
          <Col xs={24} sm={12}>
            <Card size="small" className="shadow-xs border-indigo-100 bg-indigo-50/20">
              <Statistic
                title="Tổng số dư (Tổng Thu - Tổng Chi)"
                value={balanceTotal}
                formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
                styles={{ content: { color: balanceTotal >= 0 ? '#4338ca' : '#dc2626', fontSize: '18px', fontWeight: 700 } }}
              />
            </Card>
          </Col>
          <Col xs={24} sm={12}>
            <Card size="small" className="shadow-xs border-indigo-100 bg-indigo-50/40">
              <Statistic
                title="Số dư thực tế (Đã thu - Đã chi)"
                value={balancePaid}
                formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
                styles={{ content: { color: balancePaid >= 0 ? '#4f46e5' : '#dc2626', fontSize: '18px', fontWeight: 700 } }}
              />
            </Card>
          </Col>
        </Row>
      </div>
    </div>
  );

  return (
    <>
      {/* KPI Stats - Desktop (Nguyên bản như cũ, full chiều rộng) */}
      <div className="hidden md:block">
        <div className="bg-white p-4 rounded-xl border border-gray-100">
          {statsContent}
        </div>
      </div>

      {/* Quick Summary Card - Mobile (Tone trắng xanh sáng) */}
      <div
        onClick={onOpenSummaryModal}
        className="md:hidden bg-white border border-gray-100 p-3.5 rounded-xl shadow-xs cursor-pointer active:scale-[0.99] transition-all flex items-center justify-between"
      >
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-lg bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600">
            <WalletOutlined className="text-base" />
          </div>
          <div>
            <div className="text-[11px] font-semibold text-gray-500 uppercase tracking-wider">Số dư thực tế đối ứng</div>
            <div className={`text-base font-bold tracking-tight ${balancePaid >= 0 ? 'text-emerald-600' : 'text-rose-600'}`}>
              {balancePaid >= 0 ? '+' : ''}{balancePaid.toLocaleString()} VNĐ
            </div>
          </div>
        </div>
        <div className="flex items-center gap-1 text-xs text-indigo-600 font-medium bg-indigo-50 border border-indigo-100 px-2.5 py-1 rounded-lg">
          <span>Chi tiết</span>
          <RightOutlined className="text-[10px]" />
        </div>
      </div>

      {/* Mobile Stats Modal */}
      <Modal
        title={
          <div className="flex items-center gap-2 font-semibold text-slate-800">
            <WalletOutlined /> Chi tiết thống kê tài chính
          </div>
        }
        open={isSummaryModalOpen}
        onCancel={onCloseSummaryModal}
        footer={[
          <Button key="close" type="primary" onClick={onCloseSummaryModal}>
            Đóng
          </Button>
        ]}
        width={700}
      >
        <div className="py-2">
          {statsContent}
        </div>
      </Modal>
    </>
  );
};

export default BillingMatrixSummary;
