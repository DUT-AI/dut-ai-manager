import dayjs from 'dayjs';

export interface DutyStatusTagConfig {
  color: string;
  label: string;
  className?: string;
}

// Cấu hình tag trạng thái ca trực hiển thị trên modal nghiệm thu
export const getDutyStatusTagConfig = (status: string): DutyStatusTagConfig => {
  switch (status) {
    case 'COMPLETED':
      return { color: 'success', label: 'COMPLETED (HOÀN THÀNH)' };
    case 'AWAITING_APPROVAL':
      return { color: 'gold', label: 'AWAITING APPROVAL (CHỜ DUYỆT)', className: 'font-semibold' };
    case 'REJECTED':
      return { color: 'error', label: 'REJECTED (TỪ CHỐI)', className: 'font-semibold' };
    case 'VIOLATED':
      return { color: 'error', label: 'VIOLATED (VI PHẠM)' };
    case 'CANCELLED':
      return { color: 'default', label: 'CANCELLED (HỦY)' };
    default:
      return { color: 'warning', label: 'PENDING (CHỜ TRỰC)' };
  }
};

// Khung giờ trực "HH:mm – HH:mm" từ start_time/end_time của ca trực
export const formatDutyTimeRange = (
  startTime?: string | null,
  endTime?: string | null
): string =>
  startTime
    ? `${startTime.slice(0, 5)}${endTime ? ` – ${endTime.slice(0, 5)}` : ''}`
    : 'Chưa cài đặt';

// Thời điểm nộp minh chứng dạng "HH:mm:ss DD/MM" (bỏ phần múi giờ ở cuối chuỗi)
export const formatSubmittedAt = (submittedAt?: string | null): string =>
  submittedAt
    ? dayjs(submittedAt.replace(/Z|[+-]\d{2}:\d{2}$/, '')).format('HH:mm:ss DD/MM')
    : 'Chưa nộp';
