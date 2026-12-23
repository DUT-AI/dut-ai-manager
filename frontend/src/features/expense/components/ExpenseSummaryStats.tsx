import React, { useState } from 'react';
import { Card, Col, Row, Statistic, Modal } from 'antd';
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  DollarOutlined,
  ExportOutlined,
  RightOutlined,
} from '@ant-design/icons';
import { formatCurrency } from '../utils/formatCurrency';
import type { ExpenseSummary } from '../types/expense.types';

export interface ExpenseSummaryStatsProps {
  summary?: ExpenseSummary | null;
  isLoading: boolean;
}

// KPI Stats Cards - Desktop
export const ExpenseSummaryStats: React.FC<ExpenseSummaryStatsProps> = ({ summary, isLoading }) => (
  <div className="hidden md:block mb-4">
    <Row gutter={[16, 16]}>
      <Col xs={24} sm={8}>
        <Card loading={isLoading} className="shadow-sm border-gray-100">
          <Statistic
            title="Tổng cộng tiền chi"
            value={summary?.total || 0}
            formatter={(val) => formatCurrency(Number(val))}
            prefix={<DollarOutlined className="text-blue-500 mr-2" />}
          />
        </Card>
      </Col>
      <Col xs={24} sm={8}>
        <Card loading={isLoading} className="shadow-sm border-gray-100">
          <Statistic
            title="Đã thanh toán (Đã trả)"
            value={summary?.total_paid || 0}
            formatter={(val) => formatCurrency(Number(val))}
            styles={{ content: { color: '#52c41a' } }}
            prefix={<CheckCircleOutlined className="text-green-500 mr-2" />}
          />
        </Card>
      </Col>
      <Col xs={24} sm={8}>
        <Card loading={isLoading} className="shadow-sm border-gray-100">
          <Statistic
            title="Còn nợ (Chưa trả)"
            value={summary?.total_unpaid || 0}
            formatter={(val) => formatCurrency(Number(val))}
            styles={{ content: { color: '#faad14' } }}
            prefix={<ClockCircleOutlined className="text-amber-500 mr-2" />}
          />
        </Card>
      </Col>
    </Row>
  </div>
);

// Quick Summary Card - Mobile, opens the full summary modal
export const ExpenseMobileSummary: React.FC<ExpenseSummaryStatsProps> = ({ summary }) => {
  const [isSummaryModalOpen, setIsSummaryModalOpen] = useState(false);

  return (
    <>
      <div
        onClick={() => setIsSummaryModalOpen(true)}
        className="md:hidden bg-white border border-gray-100 p-3.5 rounded-xl shadow-xs cursor-pointer active:scale-[0.99] transition-all mb-3 flex items-center justify-between"
      >
        <div className="flex items-center gap-2.5">
          <div className="w-9 h-9 rounded-lg bg-rose-50 border border-rose-100 flex items-center justify-center text-rose-600">
            <ExportOutlined className="text-base" />
          </div>
          <div>
            <div className="text-[11px] font-semibold text-gray-500 uppercase tracking-wider">Tổng chi tiêu</div>
            <div className="text-base font-bold text-gray-900 tracking-tight">
              {formatCurrency(Number(summary?.total || 0))}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-1 text-xs text-rose-600 font-medium bg-rose-50 border border-rose-100 px-2.5 py-1 rounded-lg">
          <span>Chi tiết</span>
          <RightOutlined className="text-[10px]" />
        </div>
      </div>

      {/* Mobile Summary Modal */}
      <Modal
        title={
          <div className="flex items-center gap-2">
            <DollarOutlined className="text-rose-500" />
            <span>Chi tiết thống kê chi tiêu</span>
          </div>
        }
        open={isSummaryModalOpen}
        onCancel={() => setIsSummaryModalOpen(false)}
        footer={null}
        centered
        width={400}
      >
        <div className="space-y-3 pt-2">
          <Card size="small" className="bg-slate-50 border-slate-100">
            <Statistic
              title="Tổng cộng tiền chi"
              value={summary?.total || 0}
              formatter={(val) => formatCurrency(Number(val))}
              prefix={<DollarOutlined className="text-rose-500 mr-2" />}
            />
          </Card>
          <Card size="small" className="bg-emerald-50/50 border-emerald-100">
            <Statistic
              title="Đã thanh toán (Đã trả)"
              value={summary?.total_paid || 0}
              formatter={(val) => formatCurrency(Number(val))}
              styles={{ content: { color: '#059669' } }}
              prefix={<CheckCircleOutlined className="text-emerald-500 mr-2" />}
            />
          </Card>
          <Card size="small" className="bg-amber-50/50 border-amber-100">
            <Statistic
              title="Còn nợ (Chưa trả)"
              value={summary?.total_unpaid || 0}
              formatter={(val) => formatCurrency(Number(val))}
              styles={{ content: { color: '#d97706' } }}
              prefix={<ClockCircleOutlined className="text-amber-500 mr-2" />}
            />
          </Card>
        </div>
      </Modal>
    </>
  );
};

export default ExpenseSummaryStats;
