import React from 'react';
import { Button, Popconfirm, Space, Table, Tag, Tooltip, Typography } from 'antd';
import type { TablePaginationConfig } from 'antd';
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  DeleteOutlined,
  EditOutlined,
  SwapOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { ExpenseStatus, type ExpenseInvoice, type ExpenseStatusType } from '../types/expense.types';
import { formatCurrency } from '../utils/formatCurrency';

const { Text } = Typography;

export interface ExpenseTableSectionProps {
  expenses: readonly ExpenseInvoice[];
  isLoading: boolean;
  pagination: TablePaginationConfig;
  isStatusUpdating: boolean;
  onToggleStatus: (record: ExpenseInvoice) => void;
  onEdit: (record: ExpenseInvoice) => void;
  onDelete: (id: string) => void;
}

export const ExpenseTableSection: React.FC<ExpenseTableSectionProps> = ({
  expenses,
  isLoading,
  pagination,
  isStatusUpdating,
  onToggleStatus,
  onEdit,
  onDelete,
}) => {
  const columns = [
    {
      title: 'Ngày chi',
      dataIndex: 'expense_date',
      key: 'expense_date',
      width: 120,
      render: (dateStr: string) => dayjs(dateStr).format('DD/MM/YYYY'),
    },
    {
      title: 'Số tiền',
      dataIndex: 'amount',
      key: 'amount',
      width: 150,
      render: (amount: number) => (
        <Text strong className="text-blue-600 font-semibold">
          {formatCurrency(amount)}
        </Text>
      ),
    },
    {
      title: 'Nội dung chi',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
      render: (text: string, record: ExpenseInvoice) => (
        <Tooltip
          placement="topLeft"
          title={
            <div className="space-y-1.5 p-1 max-w-md break-words">
              <div>
                <div className="font-semibold text-xs text-gray-300 mb-0.5">Nội dung chi:</div>
                <div className="text-sm text-white font-medium whitespace-pre-wrap">{text}</div>
              </div>
              {record.note && (
                <div className="pt-1.5 border-t border-gray-600/60">
                  <div className="font-semibold text-xs text-gray-300 mb-0.5">Ghi chú:</div>
                  <div className="text-xs text-gray-200 italic whitespace-pre-wrap">{record.note}</div>
                </div>
              )}
            </div>
          }
        >
          <div className="cursor-pointer max-w-full">
            <div className="font-medium text-gray-800 truncate">{text}</div>
            {record.note && (
              <div className="text-xs text-gray-500 italic truncate">
                Ghi chú: {record.note}
              </div>
            )}
          </div>
        </Tooltip>
      ),
    },
    {
      title: 'Người chi',
      dataIndex: 'spender',
      key: 'spender',
      width: 200,
      render: (_: unknown, record: ExpenseInvoice) => (
        <div>
          <div className="font-medium">{record.spender?.name || 'N/A'}</div>
          {record.spender?.email && (
            <div className="text-xs text-gray-400">{record.spender.email}</div>
          )}
        </div>
      ),
    },
    {
      title: 'Quỹ',
      key: 'fund_code',
      width: 130,
      render: (_: unknown, record: ExpenseInvoice) => {
        const isMaker = record.fund_code === 'DUT_MAKER';
        return (
          <Tag color={isMaker ? 'purple' : 'cyan'}>
            {isMaker ? 'DUT Maker' : 'DUT AI'}
          </Tag>
        );
      },
    },
    {
      title: 'Nhóm',
      dataIndex: 'team',
      key: 'team',
      width: 160,
      render: (_: unknown, record: ExpenseInvoice) => {
        const name = record.team?.team_name;
        if (!name || name === 'DUT AI' || name === 'DUT Maker') {
          return <Text type="secondary">-</Text>;
        }
        return (
          <Tag color="blue" className="font-medium">
            {name}
          </Tag>
        );
      },
    },
    {
      title: 'Tình trạng',
      dataIndex: 'status',
      key: 'status',
      width: 140,
      render: (statusVal: ExpenseStatusType) => {
        if (statusVal === ExpenseStatus.PAID) {
          return (
            <Tag color="success" icon={<CheckCircleOutlined />}>
              Đã trả
            </Tag>
          );
        }
        return (
          <Tag color="warning" icon={<ClockCircleOutlined />}>
            Chưa trả
          </Tag>
        );
      },
    },
    {
      title: 'Thao tác',
      key: 'action',
      width: 180,
      fixed: 'right' as const,
      render: (_: unknown, record: ExpenseInvoice) => (
        <Space size="small">
          <Tooltip title={record.status === ExpenseStatus.PAID ? 'Đánh dấu chưa trả' : 'Đánh dấu đã trả'}>
            <Button
              type="text"
              icon={<SwapOutlined />}
              onClick={() => onToggleStatus(record)}
              loading={isStatusUpdating}
            />
          </Tooltip>
          <Tooltip title="Chỉnh sửa">
            <Button
              type="text"
              icon={<EditOutlined />}
              onClick={() => onEdit(record)}
            />
          </Tooltip>
          <Popconfirm
            title="Xóa hóa đơn chi"
            description="Bạn có chắc chắn muốn xóa hóa đơn chi này không?"
            onConfirm={() => onDelete(record.id)}
            okText="Xóa"
            cancelText="Hủy"
            okButtonProps={{ danger: true }}
          >
            <Tooltip title="Xóa">
              <Button type="text" danger icon={<DeleteOutlined />} />
            </Tooltip>
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <Table
      dataSource={expenses}
      columns={columns}
      rowKey="id"
      loading={isLoading}
      pagination={pagination}
      scroll={{ x: 800 }}
    />
  );
};

export default ExpenseTableSection;
