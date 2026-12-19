import React from 'react';
import { Alert, Button, Modal, Tag } from 'antd';
import { ExclamationCircleOutlined } from '@ant-design/icons';
import type { DutyResponse } from '../types/duty.types';
import { useDutyChecklist } from '../hooks/useDutyChecklist';
import { getDutyStatusTagConfig } from '../utils/dutyDisplay';
import { DutyInfoSection } from './DutyInfoSection';
import { DutyChecklistSection } from './DutyChecklistSection';
import { DutyEvidenceSection } from './DutyEvidenceSection';
import { DutyDetailFooter } from './DutyDetailFooter';

interface DutyDetailModalProps {
  open: boolean;
  duty: DutyResponse | null;
  canManage?: boolean;
  onClose: () => void;
  onApprove?: (dutyId: number) => void;
  onReject?: (dutyId: number, reason: string) => void;
  onRefresh?: () => void;
}

export const DutyDetailModal: React.FC<DutyDetailModalProps> = ({
  open,
  duty,
  canManage,
  onClose,
  onReject,
  onRefresh,
}) => {
  const {
    checklist,
    candidates,
    updatingTask,
    isConfirmAllModalOpen,
    setIsConfirmAllModalOpen,
    isFinalized,
    isMissingWork,
    totalTasks,
    checkedTasks,
    uncheckedTasks,
    changeAssignee,
    deleteTask,
    updateItemStatus,
    executeApproveAll,
    initiateApproveAll,
  } = useDutyChecklist({ open, duty, canManage, onClose, onRefresh });

  if (!duty) return null;

  const evidenceImages = duty.evidence_image_urls ?? [];
  const statusTag = getDutyStatusTagConfig(duty.status);

  return (
    <>
      <Modal
        title={
          <div className="flex items-center gap-2">
            <span className="font-bold text-gray-800">Chi Tiết Nghiệm Thu Ca Trực Nhật</span>
            <Tag color={statusTag.color} className={statusTag.className}>
              {statusTag.label}
            </Tag>
          </div>
        }
        open={open}
        onCancel={onClose}
        footer={
          <DutyDetailFooter
            dutyId={duty.id}
            canManage={canManage}
            isFinalized={isFinalized}
            updatingTask={updatingTask}
            onClose={onClose}
            onInitiateApproveAll={initiateApproveAll}
            onReject={onReject}
          />
        }
        width={980}
        destroyOnClose
        className="top-6"
      >
        {/* Banner cảnh báo nếu thiếu người trực hoặc thiếu ảnh */}
        {isMissingWork && !isFinalized && (
          <Alert
            type="warning"
            showIcon
            className="mb-3 rounded-lg text-xs"
            message={
              <span className="font-semibold">
                Ca trực này mới nộp {checkedTasks.length}/{totalTasks} đầu việc ({evidenceImages.length} ảnh). Còn{' '}
                {uncheckedTasks.length} bạn chưa nộp minh chứng!
              </span>
            }
            description="Bạn có thể duyệt riêng từng bạn bằng nút bên dưới hoặc bấm 'Duyệt đạt tất cả'."
          />
        )}

        {/* BỐ CỤC 2 CỘT MỞ RỘNG (DESKTOP) */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* CỘT TRÁI: THÔNG TIN CA TRỰC & PHÂN CÔNG TỪNG BẠN */}
          <div className="space-y-3">
            <DutyInfoSection duty={duty} />
            <DutyChecklistSection
              checklist={checklist}
              candidates={candidates}
              canManage={canManage}
              isFinalized={isFinalized}
              updatingTask={updatingTask}
              onChangeAssignee={changeAssignee}
              onDeleteTask={deleteTask}
              onUpdateItemStatus={updateItemStatus}
            />
          </div>

          {/* CỘT PHẢI: MINH CHỨNG THÀNH PHẨM (ẢNH CHỤP) */}
          <DutyEvidenceSection evidenceImages={evidenceImages} />
        </div>
      </Modal>

      {/* Modal xác nhận thông minh khi Duyệt tất cả nhưng chưa đủ việc/ảnh */}
      <Modal
        title={
          <div className="flex items-center gap-2 text-amber-600">
            <ExclamationCircleOutlined className="text-xl" />
            <span className="font-bold text-gray-800">Xác nhận nghiệm thu ca trực chưa đủ minh chứng</span>
          </div>
        }
        open={isConfirmAllModalOpen}
        onCancel={() => setIsConfirmAllModalOpen(false)}
        footer={null}
        destroyOnClose
      >
        <div className="py-2 space-y-3">
          <Alert
            type="warning"
            showIcon
            message="Phát hiện nhiệm vụ chưa hoàn tất"
            description={
              <div className="text-xs space-y-1 mt-1">
                <div>
                  • Tổng đầu việc: <strong>{totalTasks} việc</strong>
                </div>
                <div>
                  • Đã tick nộp minh chứng: <strong>{checkedTasks.length} việc</strong>
                </div>
                <div className="text-rose-600 font-semibold">
                  • Chưa nộp minh chứng: {uncheckedTasks.length} bạn (
                  {uncheckedTasks.map((t) => t.assignee_name || t.title).join(', ')})
                </div>
              </div>
            }
          />

          <div className="text-xs text-gray-600 font-medium">
            Vui lòng chọn phương án nghiệm thu:
          </div>

          <div className="space-y-2 pt-1">
            <div className="p-3 border rounded-xl bg-emerald-50/60 border-emerald-200">
              <div className="font-semibold text-emerald-900 text-xs mb-1">
                Phương án 1: Chỉ công nhận các bạn ĐÃ TRỰC
              </div>
              <div className="text-[11px] text-gray-600 mb-2">
                Hệ thống duyệt <strong>ĐẠT</strong> cho {checkedTasks.length} bạn đã nộp. Những bạn còn lại
                ({uncheckedTasks.length} bạn) sẽ bị ghi nhận <strong>CHƯA ĐẠT</strong> và tiếp tục quay bốc thăm ở buổi sau.
              </div>
              <Button
                type="primary"
                block
                className="bg-emerald-600 hover:bg-emerald-500 font-semibold text-xs h-8"
                loading={updatingTask}
                onClick={() => executeApproveAll(false)}
              >
                Chỉ duyệt cho các bạn đã nộp ({checkedTasks.length} bạn)
              </Button>
            </div>

            <div className="p-3 border rounded-xl bg-gray-50 border-gray-200">
              <div className="font-semibold text-gray-800 text-xs mb-1">
                Phương án 2: Duyệt ĐẠT cho toàn bộ cả nhóm
              </div>
              <div className="text-[11px] text-gray-500 mb-2">
                Áp dụng nếu Admin xác nhận cả nhóm đều có mặt trực đầy đủ nhưng quên chụp ảnh. Cả {totalTasks} bạn
                đều được tính hoàn thành vòng trực này.
              </div>
              <Button
                block
                className="text-xs h-8"
                loading={updatingTask}
                onClick={() => executeApproveAll(true)}
              >
                Duyệt ĐẠT cả {totalTasks} bạn
              </Button>
            </div>
          </div>
        </div>
      </Modal>
    </>
  );
};
