import { Card, Col, Modal, Row, Statistic } from 'antd';
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  DollarOutlined,
  RightOutlined,
} from '@ant-design/icons';
import type { BillingSummary } from '@/features/billing/types/billing.types';

interface InvoiceSummaryStatsProps {
  summary?: BillingSummary | null;
  isLoading: boolean;
  isSummaryModalOpen: boolean;
  onOpenSummaryModal: () => void;
  onCloseSummaryModal: () => void;
}

/**
 * Billing summary KPIs: desktop statistic cards, mobile quick summary card
 * and the mobile summary detail modal.
 */
const InvoiceSummaryStats = ({
  summary,
  isLoading,
  isSummaryModalOpen,
  onOpenSummaryModal,
  onCloseSummaryModal,
}: InvoiceSummaryStatsProps) => (
  <>
    {/* KPI Stat Cards - Desktop */}
    <div className="hidden md:block mb-4">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={8}>
          <Card loading={isLoading} className="shadow-sm border-gray-100">
            <Statistic
              title="Tổng số tiền quỹ (Quỹ & Phạt)"
              value={summary?.total_amount || 0}
              formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
              prefix={<DollarOutlined className="text-blue-500 mr-2" />}
            />
          </Card>
        </Col>
        <Col xs={24} sm={8}>
          <Card loading={isLoading} className="shadow-sm border-gray-100">
            <Statistic
              title="Đã nhập vào (Đã thanh toán)"
              value={summary?.paid_amount || 0}
              formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
              styles={{ content: { color: '#52c41a' } }}
              prefix={<CheckCircleOutlined className="text-green-500 mr-2" />}
            />
          </Card>
        </Col>
        <Col xs={24} sm={8}>
          <Card loading={isLoading} className="shadow-sm border-gray-100">
            <Statistic
              title="Chưa thanh toán (Chờ nộp quỹ)"
              value={summary?.unpaid_amount || 0}
              formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
              styles={{ content: { color: '#faad14' } }}
              prefix={<ClockCircleOutlined className="text-amber-500 mr-2" />}
            />
          </Card>
        </Col>
      </Row>
    </div>

    {/* Quick Summary Card - Mobile */}
    <div
      onClick={onOpenSummaryModal}
      className="md:hidden bg-white border border-gray-100 p-3.5 rounded-xl shadow-xs cursor-pointer active:scale-[0.99] transition-all mb-3 flex items-center justify-between"
    >
      <div className="flex items-center gap-2.5">
        <div className="w-9 h-9 rounded-lg bg-blue-50 border border-blue-100 flex items-center justify-center text-blue-600">
          <DollarOutlined className="text-base" />
        </div>
        <div>
          <div className="text-[11px] font-semibold text-gray-500 uppercase tracking-wider">Tổng tiền quỹ</div>
          <div className="text-base font-bold text-gray-900 tracking-tight">
            {Number(summary?.total_amount || 0).toLocaleString()} VNĐ
          </div>
        </div>
      </div>
      <div className="flex items-center gap-1 text-xs text-blue-600 font-medium bg-blue-50 border border-blue-100 px-2.5 py-1 rounded-lg">
        <span>Chi tiết</span>
        <RightOutlined className="text-[10px]" />
      </div>
    </div>

    {/* Mobile Summary Modal */}
    <Modal
      title={
        <div className="flex items-center gap-2">
          <DollarOutlined className="text-blue-500" />
          <span>Chi tiết thống kê quỹ</span>
        </div>
      }
      open={isSummaryModalOpen}
      onCancel={onCloseSummaryModal}
      footer={null}
      centered
      width={400}
    >
      <div className="space-y-3 pt-2">
        <Card size="small" className="bg-slate-50 border-slate-100">
          <Statistic
            title="Tổng số tiền quỹ (Quỹ & Phạt)"
            value={summary?.total_amount || 0}
            formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
            prefix={<DollarOutlined className="text-blue-500 mr-2" />}
          />
        </Card>
        <Card size="small" className="bg-emerald-50/50 border-emerald-100">
          <Statistic
            title="Đã nhập vào (Đã thanh toán)"
            value={summary?.paid_amount || 0}
            formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
            styles={{ content: { color: '#059669' } }}
            prefix={<CheckCircleOutlined className="text-emerald-500 mr-2" />}
          />
        </Card>
        <Card size="small" className="bg-amber-50/50 border-amber-100">
          <Statistic
            title="Chưa thanh toán (Chờ nộp quỹ)"
            value={summary?.unpaid_amount || 0}
            formatter={(val) => `${Number(val).toLocaleString()} VNĐ`}
            styles={{ content: { color: '#d97706' } }}
            prefix={<ClockCircleOutlined className="text-amber-500 mr-2" />}
          />
        </Card>
      </div>
    </Modal>
  </>
);

export default InvoiceSummaryStats;
