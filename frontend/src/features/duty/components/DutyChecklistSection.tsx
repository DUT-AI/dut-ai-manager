import React from 'react';
import { Button, Popconfirm, Select, Space, Tag, Tooltip, Typography } from 'antd';
import { CheckOutlined, CloseOutlined, DeleteOutlined } from '@ant-design/icons';
import type { DutyChecklistItem, TeamCandidateMember } from '../types/duty.types';

const { Text } = Typography;

interface DutyChecklistSectionProps {
  checklist: DutyChecklistItem[];
  candidates: TeamCandidateMember[];
  canManage?: boolean;
  isFinalized: boolean;
  updatingTask: boolean;
  onChangeAssignee: (itemId: string, newUserId: number) => void;
  onDeleteTask: (itemId: string) => void;
  onUpdateItemStatus: (
    itemId: string,
    status: 'APPROVED' | 'REJECTED' | 'PENDING'
  ) => void;
}

export const DutyChecklistSection: React.FC<DutyChecklistSectionProps> = ({
  checklist,
  candidates,
  canManage,
  isFinalized,
  updatingTask,
  onChangeAssignee,
  onDeleteTask,
  onUpdateItemStatus,
}) => {
  const totalTasks = checklist.length;
  const checkedTasks = checklist.filter((item) => item.checked);

  return (
    <div>
      <div className="font-semibold text-gray-800 text-xs mb-1.5 flex justify-between items-center">
        <span>Phân công & Nghiệm thu từng bạn:</span>
        <span className="text-[11px] text-gray-500 font-normal">
          ({checkedTasks.length}/{totalTasks} đã tick làm)
        </span>
      </div>

      {checklist.length > 0 ? (
        <div className="space-y-1.5 max-h-[280px] overflow-y-auto pr-1">
          {checklist.map((item) => {
            const isApproved = item.status === 'APPROVED';
            const isRejected = item.status === 'REJECTED';

            return (
              <div
                key={item.id}
                className={`flex justify-between items-center p-2 rounded-lg border text-xs transition-colors ${isApproved
                  ? 'bg-emerald-50/80 border-emerald-200'
                  : isRejected
                    ? 'bg-rose-50/80 border-rose-200'
                    : 'bg-white border-gray-200'
                  }`}
              >
                <div className="flex-1 min-w-0 pr-2">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span className="font-medium text-gray-800">
                      {item.checked ? '✅ ' : '⬜ '}
                      {item.title}
                    </span>
                    {item.assignee_name && (
                      <Tag color="indigo" className="m-0 font-medium text-[11px]">
                        👤 {item.assignee_name}
                      </Tag>
                    )}
                  </div>
                  {!item.checked && (
                    <span className="text-[11px] text-amber-600 block mt-0.5">
                      • Chưa nộp minh chứng / chưa tick
                    </span>
                  )}
                </div>

                {/* Nút đổi người / xóa đầu việc chưa làm & nút nghiệm thu từng bạn */}
                {canManage && !isFinalized ? (
                  <div className="flex items-center gap-1.5 flex-shrink-0">
                    {isApproved ? (
                      <Tag color="success" className="m-0 font-semibold text-[10px]">
                        Đạt chuẩn
                      </Tag>
                    ) : isRejected ? (
                      <Tag color="error" className="m-0 font-semibold text-[10px]">
                        Chưa đạt
                      </Tag>
                    ) : null}

                    {/* Nếu chưa tick hoàn thành: Cho phép đổi người phụ trách hoặc xóa đầu việc */}
                    {!item.checked && (
                      <Space orientation="horizontal" size={4}>
                        {candidates.length > 0 && (
                          <Select
                            size="small"
                            showSearch
                            optionFilterProp="label"
                            value={item.assignee_id || undefined}
                            placeholder="Đổi bạn..."
                            className="w-28 text-[11px]"
                            disabled={updatingTask}
                            onChange={(newVal) => onChangeAssignee(item.id, newVal)}
                            options={candidates.map((c) => ({
                              value: c.id,
                              label: c.name,
                            }))}
                          />
                        )}
                        <Popconfirm
                          title="Xóa đầu việc này?"
                          description="Xóa việc này thì bạn được giao sẽ không bị tính vi phạm."
                          onConfirm={() => onDeleteTask(item.id)}
                          okText="Xóa"
                          cancelText="Hủy"
                          okButtonProps={{ danger: true, size: 'small' }}
                          cancelButtonProps={{ size: 'small' }}
                        >
                          <Tooltip title="Xóa đầu việc">
                            <Button
                              size="small"
                              type="text"
                              danger
                              icon={<DeleteOutlined />}
                              disabled={updatingTask}
                            />
                          </Tooltip>
                        </Popconfirm>
                      </Space>
                    )}

                    <Tooltip title={isApproved ? 'Đã duyệt đạt' : 'Duyệt đạt cho bạn này'}>
                      <Button
                        size="small"
                        type={isApproved ? 'primary' : 'default'}
                        className={isApproved ? '!bg-emerald-600' : 'text-emerald-700 hover:!border-emerald-500'}
                        icon={<CheckOutlined />}
                        disabled={updatingTask}
                        onClick={() => onUpdateItemStatus(item.id, 'APPROVED')}
                      />
                    </Tooltip>

                    <Tooltip title={isRejected ? 'Đã từ chối' : 'Đánh dấu chưa đạt / Trốn trực'}>
                      <Button
                        size="small"
                        danger
                        type={isRejected ? 'primary' : 'default'}
                        icon={<CloseOutlined />}
                        disabled={updatingTask}
                        onClick={() => onUpdateItemStatus(item.id, 'REJECTED')}
                      />
                    </Tooltip>
                  </div>
                ) : (
                  <div>
                    {isApproved && <Tag color="success" className="m-0 text-[10px]">Đạt chuẩn</Tag>}
                    {isRejected && <Tag color="error" className="m-0 text-[10px]">Không đạt</Tag>}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <Text type="secondary" className="text-xs">Chưa ghi nhận danh sách đầu việc</Text>
      )}
    </div>
  );
};
