import { Modal, Space, Avatar, Typography, Tag, Table, Spin, Empty } from 'antd';
import { TrophyOutlined, WarningOutlined, UserOutlined, CalendarOutlined, FileTextOutlined } from '@ant-design/icons';
import dayjs from 'dayjs';
import type { ColumnsType } from 'antd/es/table';
import type { Schema } from '@/types/api';
import type { BonusPointResponse, PermissionRequestResponse } from '@/features/activity/types/activity.types';
import type { ViolationResponse } from '@/features/violations/types/violation.types';
import { useBonusPoints } from '@/features/activity';
import {
  useViolations,
  getViolationEntryTypeColor,
  getViolationEntryTypeLabel,
} from '@/features/violations';
import { usePermissionRequests } from '@/features/rbac/hooks/usePermissionRequests';
import {
  CATEGORY_COLORS,
  CATEGORY_LABELS,
  STATUS_COLORS,
  STATUS_LABELS,
} from '@/features/rbac/components/permissions/constants';

const { Text, Title } = Typography;

type UserSummary = Schema<'UserSummaryDto'>;

interface UserRecordDetailModalProps {
  isOpen: boolean;
  onClose: () => void;
  user: UserSummary | null;
  type: 'bonus' | 'violation' | 'permission';
  totalValue?: number;
  month?: number;
  year?: number;
  isMobile?: boolean;
}

export const UserRecordDetailModal = ({
  isOpen,
  onClose,
  user,
  type,
  totalValue = 0,
  month,
  year,
  isMobile,
}: UserRecordDetailModalProps) => {
  const isBonus = type === 'bonus';
  const isPermission = type === 'permission';

  const { data: bonusPoints = [], isLoading: isBonusLoading } = useBonusPoints({
    userId: user?.id,
    month,
    year,
    pageSize: 100,
    enabled: isOpen && !!user?.id && isBonus,
  });

  const { data: violationsResult, isLoading: isViolationLoading } = useViolations({
    userId: user?.id,
    month,
    year,
    pageSize: 100,
    enabled: isOpen && !!user?.id && !isBonus && !isPermission,
  });
  const violations = violationsResult?.data ?? [];

  const { data: permissionRequests = [], isLoading: isPermissionLoading } = usePermissionRequests({
    userId: user?.id,
    month,
    year,
    pageSize: 100,
    enabled: isOpen && !!user?.id && isPermission,
  });

  const loading = isBonus ? isBonusLoading : isPermission ? isPermissionLoading : isViolationLoading;

  const bonusColumns: ColumnsType<BonusPointResponse> = [
    {
      title: 'Thời gian',
      dataIndex: 'occurred_at',
      key: 'occurred_at',
      width: 140,
      render: (dateStr: string) => (
        <Space size="small">
          <CalendarOutlined className="text-gray-400" />
          <Text className="text-sm">{dayjs(dateStr).format('DD/MM/YYYY HH:mm')}</Text>
        </Space>
      ),
    },
    {
      title: 'Loại',
      dataIndex: 'entry_type',
      key: 'entry_type',
      width: 100,
      render: (entryType: string) => (
        <Tag color={entryType === 'REVERSAL' ? 'red' : 'green'}>{entryType}</Tag>
      ),
    },
    {
      title: 'Hoạt động',
      dataIndex: 'activity_type',
      key: 'activity_type',
      width: 140,
      render: (activityType: string) => <Tag color="blue">{activityType}</Tag>,
    },
    {
      title: 'Lý do cộng điểm',
      dataIndex: 'reason',
      key: 'reason',
      render: (reason: string) => <Text>{reason}</Text>,
    },
    {
      title: 'Điểm',
      dataIndex: 'points',
      key: 'points',
      width: 90,
      align: 'right',
      render: (pts: number, record: BonusPointResponse) => (
        <Tag color={record.entry_type === 'REVERSAL' ? 'red' : 'green'} className="font-semibold text-sm px-2 py-0.5">
          {record.entry_type === 'REVERSAL' ? `-${pts}` : `+${pts}`}
        </Tag>
      ),
    },
  ];

  const violationColumns: ColumnsType<ViolationResponse> = [
    {
      title: 'Thời gian',
      dataIndex: 'occurred_at',
      key: 'occurred_at',
      width: 140,
      render: (dateStr: string) => (
        <Space size="small">
          <CalendarOutlined className="text-gray-400" />
          <Text className="text-sm">{dayjs(dateStr).format('DD/MM/YYYY HH:mm')}</Text>
        </Space>
      ),
    },
    {
      title: 'Loại',
      dataIndex: 'entry_type',
      key: 'entry_type',
      width: 130,
      render: (entryType: string) => (
        <Tag color={getViolationEntryTypeColor(entryType)}>
          {getViolationEntryTypeLabel(entryType)}
        </Tag>
      ),
    },
    {
      title: 'Trọng số',
      dataIndex: 'weight_delta',
      key: 'weight_delta',
      width: 90,
      align: 'right',
      render: (delta: number) => (
        <Text strong type={delta >= 0 ? 'danger' : 'success'}>{delta >= 0 ? `+${delta}` : delta}</Text>
      ),
    },
    {
      title: 'Lý do vi phạm',
      dataIndex: 'reason',
      key: 'reason',
      render: (reason: string) => <Text>{reason}</Text>,
    },
  ];

  const permissionColumns: ColumnsType<PermissionRequestResponse> = [
    {
      title: 'Ngày gửi',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 140,
      render: (dateStr: string) => (
        <Space size="small">
          <CalendarOutlined className="text-gray-400" />
          <Text className="text-sm">{dayjs(dateStr).format('DD/MM/YYYY HH:mm')}</Text>
        </Space>
      ),
    },
    {
      title: 'Loại',
      dataIndex: 'category',
      key: 'category',
      width: 150,
      render: (category: string) => {
        const key = String(category).toLowerCase();
        return <Tag color={CATEGORY_COLORS[key]}>{CATEGORY_LABELS[key] || category}</Tag>;
      },
    },
    {
      title: 'Lý do',
      dataIndex: 'note',
      key: 'note',
      ellipsis: true,
      render: (note: string) => <Text>{note || '--'}</Text>,
    },
    {
      title: 'Trạng thái',
      dataIndex: 'status',
      key: 'status',
      width: 110,
      render: (status: string) => {
        const key = String(status).toLowerCase();
        return <Tag color={STATUS_COLORS[key]}>{STATUS_LABELS[key] || status}</Tag>;
      },
    },
  ];

  return (
    <Modal
      title={
        <Space size="middle" className="py-1">
          {isBonus ? (
            <TrophyOutlined className="text-yellow-500 text-xl" />
          ) : isPermission ? (
            <FileTextOutlined className="text-indigo-500 text-xl" />
          ) : (
            <WarningOutlined className="text-red-500 text-xl" />
          )}
          <span className="text-lg">
            Chi tiết {isBonus ? 'điểm cộng' : isPermission ? 'đơn xin phép' : 'vi phạm'} thành viên
          </span>
        </Space>
      }
      open={isOpen}
      onCancel={onClose}
      footer={null}
      width={isMobile ? '95%' : 680}
      centered
      destroyOnClose
    >
      {user && (
        <div className="py-2">
          <div className="flex items-center justify-between p-4 mb-4 rounded-xl bg-gray-50 border border-gray-100">
            <Space size="middle">
              <Avatar src={user.avatar_url ?? undefined} icon={<UserOutlined />} size={48} className="border border-indigo-100" />
              <div>
                <Title level={5} className="!mb-0">{user.name}</Title>
                <Text type="secondary" className="text-xs">{user.email}</Text>
              </div>
            </Space>
            <div className="text-right">
              <Text type="secondary" className="text-xs block">
                Tổng {isBonus ? 'Điểm cộng' : isPermission ? 'Số đơn' : 'Vi phạm'}
              </Text>
              {isPermission ? (
                <Text strong className="text-xl text-indigo-600">{totalValue}</Text>
              ) : (
                <Text strong className="text-xl" type={isBonus ? 'success' : 'danger'}>
                  {isBonus ? `+${totalValue}` : `${totalValue} lượt`}
                </Text>
              )}
            </div>
          </div>

          {loading ? (
            <div className="py-12 text-center">
              <Spin tip="Đang tải danh sách..." />
            </div>
          ) : isBonus ? (
            bonusPoints.length > 0 ? (
              <Table
                columns={bonusColumns}
                dataSource={bonusPoints}
                rowKey="id"
                pagination={{ pageSize: 5 }}
                size="small"
                className="mt-2"
              />
            ) : (
              <Empty description="Không có bản ghi điểm cộng nào" className="my-8" />
            )
          ) : isPermission ? (
            permissionRequests.length > 0 ? (
              <Table
                columns={permissionColumns}
                dataSource={permissionRequests}
                rowKey="id"
                pagination={{ pageSize: 5 }}
                size="small"
                className="mt-2"
              />
            ) : (
              <Empty description="Không có đơn xin phép nào" className="my-8" />
            )
          ) : (
            violations.length > 0 ? (
              <Table
                columns={violationColumns}
                dataSource={violations}
                rowKey="id"
                pagination={{ pageSize: 5 }}
                size="small"
                className="mt-2"
              />
            ) : (
              <Empty description="Không có bản ghi vi phạm nào" className="my-8" />
            )
          )}
        </div>
      )}
    </Modal>
  );
};
