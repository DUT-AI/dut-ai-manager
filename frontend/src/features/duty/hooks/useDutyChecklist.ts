import { useEffect, useState } from 'react';
import { message } from 'antd';
import { dutyService } from '../services/duty.service';
import type {
  DutyChecklistItem,
  DutyResponse,
  TeamCandidateMember,
} from '../types/duty.types';

interface UseDutyChecklistOptions {
  open: boolean;
  duty: DutyResponse | null;
  canManage?: boolean;
  onClose: () => void;
  onRefresh?: () => void;
}

export const useDutyChecklist = ({
  open,
  duty,
  canManage,
  onClose,
  onRefresh,
}: UseDutyChecklistOptions) => {
  const [checklist, setChecklist] = useState<DutyChecklistItem[]>([]);
  const [updatingTask, setUpdatingTask] = useState(false);
  const [candidates, setCandidates] = useState<TeamCandidateMember[]>([]);

  // State cho Modal cảnh báo thông minh khi duyệt tất cả
  const [isConfirmAllModalOpen, setIsConfirmAllModalOpen] = useState(false);

  // Tải danh sách thành viên của nhóm để phục vụ đổi phân công
  useEffect(() => {
    if (open && duty && canManage) {
      const primaryTeamId = duty.team_ids?.[0];
      if (primaryTeamId) {
        dutyService.getCandidates(Number(primaryTeamId)).then((res) => {
          if (res.data?.all_members) {
            setCandidates(res.data.all_members);
          }
        }).catch(() => { });
      }
    }
  }, [open, duty, canManage]);

  useEffect(() => {
    if (duty) {
      setChecklist(duty.checklist || []);
    } else {
      setChecklist([]);
    }
  }, [duty]);

  // Ca trực đã hoàn tất hoặc bị hủy thì không cho phép duyệt lại nhiều lần
  const isFinalized =
    duty?.status === 'COMPLETED' || duty?.status === 'CANCELLED';

  const totalTasks = checklist.length;
  const checkedTasks = checklist.filter((item) => item.checked);
  const uncheckedTasks = checklist.filter((item) => !item.checked);
  const imageCount = (duty?.evidence_image_urls ?? []).length;

  // Ca trực có bị thiếu việc hoặc thiếu ảnh không?
  const isMissingWork =
    totalTasks > 0 && (checkedTasks.length < totalTasks || imageCount < totalTasks);

  // Đổi người phân công cho một đầu việc chưa hoàn thành
  const changeAssignee = async (itemId: string, newUserId: number) => {
    if (!duty || isFinalized) return;
    const selectedMember = candidates.find((m) => m.id === newUserId);
    const updatedChecklist = checklist.map((item) =>
      item.id === itemId
        ? {
          ...item,
          assignee_id: newUserId,
          assignee_name: selectedMember ? selectedMember.name : `Thành viên #${newUserId}`,
          status: 'PENDING' as const,
        }
        : item
    );
    setChecklist(updatedChecklist);

    try {
      setUpdatingTask(true);
      await dutyService.updateDuty(duty.id, { checklist: updatedChecklist });
      message.success(`Đã đổi người phân công sang: ${selectedMember?.name || newUserId}`);
      onRefresh?.();
    } catch {
      message.error('Không thể cập nhật người phân công');
    } finally {
      setUpdatingTask(false);
    }
  };

  // Xóa bớt một đầu việc chưa hoàn thành (bạn được giao trước đó sẽ không bị tính vi phạm)
  const deleteTask = async (itemId: string) => {
    if (!duty || isFinalized) return;
    const targetItem = checklist.find((i) => i.id === itemId);
    const updatedChecklist = checklist.filter((item) => item.id !== itemId);
    setChecklist(updatedChecklist);

    try {
      setUpdatingTask(true);
      await dutyService.updateDuty(duty.id, { checklist: updatedChecklist });
      message.success(`Đã xóa đầu việc "${targetItem?.title}".`);
      onRefresh?.();
    } catch {
      message.error('Không thể xóa đầu việc');
    } finally {
      setUpdatingTask(false);
    }
  };

  // Duyệt hoặc từ chối từng đầu việc / từng bạn riêng lẻ
  const updateItemStatus = async (
    itemId: string,
    status: 'APPROVED' | 'REJECTED' | 'PENDING'
  ) => {
    if (!duty || isFinalized) return;

    const targetItem = checklist.find((i) => i.id === itemId);
    // Nếu bạn này đã có cùng trạng thái thì không gọi lại
    if (targetItem?.status === status) {
      message.info('Trạng thái này đã được thiết lập');
      return;
    }

    const updatedChecklist = checklist.map((item) =>
      item.id === itemId ? { ...item, status } : item
    );
    setChecklist(updatedChecklist);

    try {
      setUpdatingTask(true);
      await dutyService.updateDuty(duty.id, {
        checklist: updatedChecklist,
      });

      const personName = targetItem?.assignee_name || 'Học viên';

      if (status === 'APPROVED') {
        message.success(`Đã đánh giá ĐẠT cho ${personName} (${targetItem?.title})`);
      } else if (status === 'REJECTED') {
        message.warning(`Đã đánh dấu CHƯA ĐẠT cho ${personName} (${targetItem?.title})`);
      }

      onRefresh?.();
    } catch {
      message.error('Không thể cập nhật trạng thái nhiệm vụ');
    } finally {
      setUpdatingTask(false);
    }
  };

  const executeApproveAll = async (forceApproveAllEvenUnchecked: boolean) => {
    if (!duty || isFinalized) return;

    try {
      setUpdatingTask(true);
      // Đánh dấu status cho từng item:
      const updatedChecklist = checklist.map((item) => {
        if (item.checked || forceApproveAllEvenUnchecked) {
          return { ...item, status: 'APPROVED' as const };
        } else {
          return {
            ...item,
            status: 'REJECTED' as const,
            rejection_reason: 'Không nộp minh chứng / Chưa hoàn thành trực nhật',
          };
        }
      });

      // Lưu checklist đã phân loại
      await dutyService.updateDuty(duty.id, {
        checklist: updatedChecklist,
      });

      // Gọi API approve ca trực
      await dutyService.approveDuty(duty.id);
      message.success('Đã nghiệm thu xong ca trực!');
      setIsConfirmAllModalOpen(false);
      onRefresh?.();
      onClose();
    } catch (err: unknown) {
      const errorObj = err as { response?: { data?: { message?: string } } };
      message.error(errorObj.response?.data?.message || 'Không thể hoàn tất duyệt ca trực');
    } finally {
      setUpdatingTask(false);
    }
  };

  // Xử lý khi Admin nhấn "Duyệt đạt tất cả"
  const initiateApproveAll = () => {
    if (isFinalized) {
      message.warning('Ca trực này đã hoàn thành nghiệm thu, không thể duyệt lại!');
      return;
    }

    if (isMissingWork) {
      // Bật modal cảnh báo xác nhận thông minh
      setIsConfirmAllModalOpen(true);
    } else {
      // Đầy đủ 100% việc và ảnh -> duyệt bình thường
      executeApproveAll(false);
    }
  };

  return {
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
  };
};
