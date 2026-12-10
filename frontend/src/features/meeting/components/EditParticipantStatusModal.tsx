import { useEffect } from 'react';
import { Modal, Form, Select, DatePicker, message } from 'antd';
import dayjs, { type Dayjs } from 'dayjs';
import type {
  AttendanceStatus,
  ParticipantResponse,
  PunctualityStatus,
  UpdateParticipantStatusPayload,
} from '@/features/meeting/types/meeting.types';
import {
  AttendanceStatus as AttendanceStatusEnum,
  PunctualityStatus as PunctualityStatusEnum,
} from '@/features/meeting/types/meeting.types';

interface Props {
  open: boolean;
  participant: ParticipantResponse | null;
  onClose: () => void;
  onSubmit: (payload: UpdateParticipantStatusPayload) => Promise<void>;
  loading?: boolean;
}

interface EditParticipantStatusFormValues {
  attendance_status: AttendanceStatus;
  punctuality_status: PunctualityStatus;
  check_in_at?: Dayjs | null;
  check_out_at?: Dayjs | null;
}

const ATTENDANCE_STATUS_OPTIONS: { label: string; value: AttendanceStatus }[] = [
  { label: '⚪ Chưa check-in', value: AttendanceStatusEnum.NOT_CHECKED_IN },
  { label: '🟢 Đang tham gia (Đã check-in)', value: AttendanceStatusEnum.CHECKED_IN },
  { label: '✅ Đã hoàn thành (Đã check-out)', value: AttendanceStatusEnum.CHECKED_OUT },
  { label: '🔴 Vắng mặt', value: AttendanceStatusEnum.ABSENT },
];

const VALID_PUNCTUALITY_BY_ATTENDANCE: Record<AttendanceStatus, PunctualityStatus[]> = {
  [AttendanceStatusEnum.NOT_CHECKED_IN]: [
    PunctualityStatusEnum.PENDING,
    PunctualityStatusEnum.ABSENT_EXCUSED,
  ],
  [AttendanceStatusEnum.CHECKED_IN]: [
    PunctualityStatusEnum.ON_TIME,
    PunctualityStatusEnum.LATE_EXCUSED,
    PunctualityStatusEnum.LATE_UNEXCUSED,
  ],
  [AttendanceStatusEnum.CHECKED_OUT]: [
    PunctualityStatusEnum.ON_TIME,
    PunctualityStatusEnum.LATE_EXCUSED,
    PunctualityStatusEnum.LATE_UNEXCUSED,
  ],
  [AttendanceStatusEnum.ABSENT]: [
    PunctualityStatusEnum.ABSENT_EXCUSED,
    PunctualityStatusEnum.ABSENT_UNEXCUSED,
  ],
};

const PUNCTUALITY_LABELS: Record<PunctualityStatus, string> = {
  [PunctualityStatusEnum.PENDING]: '⏳ Chưa đánh giá',
  [PunctualityStatusEnum.ON_TIME]: '🟢 Đúng giờ',
  [PunctualityStatusEnum.LATE_EXCUSED]: '🔵 Trễ (Có phép)',
  [PunctualityStatusEnum.LATE_UNEXCUSED]: '🟠 Trễ (Không phép)',
  [PunctualityStatusEnum.ABSENT_EXCUSED]: '🟣 Vắng (Có phép)',
  [PunctualityStatusEnum.ABSENT_UNEXCUSED]: '🔴 Vắng (Không phép)',
};

export const EditParticipantStatusModal = ({
  open,
  participant,
  onClose,
  onSubmit,
  loading,
}: Props) => {
  const [form] = Form.useForm<EditParticipantStatusFormValues>();
  const watchedAttendanceStatus = Form.useWatch('attendance_status', form);

  const activeAttendanceStatus =
    watchedAttendanceStatus ?? participant?.attendance_status ?? AttendanceStatusEnum.NOT_CHECKED_IN;
  const allowedPunctualityOptions =
    VALID_PUNCTUALITY_BY_ATTENDANCE[activeAttendanceStatus] ?? [PunctualityStatusEnum.PENDING];

  const isCheckInDisabled =
    activeAttendanceStatus === AttendanceStatusEnum.NOT_CHECKED_IN ||
    activeAttendanceStatus === AttendanceStatusEnum.ABSENT;
  const isCheckOutDisabled = activeAttendanceStatus !== AttendanceStatusEnum.CHECKED_OUT;

  useEffect(() => {
    if (open && participant) {
      form.setFieldsValue({
        attendance_status: participant.attendance_status,
        punctuality_status: participant.punctuality_status,
        check_in_at: participant.check_in_at ? dayjs(participant.check_in_at) : null,
        check_out_at: participant.check_out_at ? dayjs(participant.check_out_at) : null,
      });
    } else {
      form.resetFields();
    }
  }, [open, participant, form]);

  const handleAttendanceStatusChange = (nextAttendance: AttendanceStatus) => {
    const validOptions = VALID_PUNCTUALITY_BY_ATTENDANCE[nextAttendance];
    const currentPunctuality = form.getFieldValue('punctuality_status');

    const updates: Partial<EditParticipantStatusFormValues> = {};
    if (!currentPunctuality || !validOptions.includes(currentPunctuality)) {
      updates.punctuality_status = validOptions[0];
    }

    if (
      nextAttendance === AttendanceStatusEnum.NOT_CHECKED_IN ||
      nextAttendance === AttendanceStatusEnum.ABSENT
    ) {
      updates.check_in_at = null;
      updates.check_out_at = null;
    } else if (nextAttendance === AttendanceStatusEnum.CHECKED_IN) {
      updates.check_out_at = null;
    }

    if (Object.keys(updates).length > 0) {
      form.setFieldsValue(updates);
    }
  };

  const handleFinish = async (values: EditParticipantStatusFormValues) => {
    try {
      const canHaveCheckIn =
        values.attendance_status === AttendanceStatusEnum.CHECKED_IN ||
        values.attendance_status === AttendanceStatusEnum.CHECKED_OUT;
      const canHaveCheckOut = values.attendance_status === AttendanceStatusEnum.CHECKED_OUT;

      const payload: UpdateParticipantStatusPayload = {
        attendance_status: values.attendance_status,
        punctuality_status: values.punctuality_status,
        check_in_at:
          canHaveCheckIn && values.check_in_at ? values.check_in_at.toISOString() : null,
        check_out_at:
          canHaveCheckOut && values.check_out_at ? values.check_out_at.toISOString() : null,
      };
      await onSubmit(payload);
      message.success('Cập nhật trạng thái thành viên thành công');
      onClose();
    } catch (err: unknown) {
      const apiError = err as { response?: { data?: { message?: string } } };
      message.error(apiError?.response?.data?.message || 'Có lỗi xảy ra khi cập nhật');
    }
  };

  return (
    <Modal
      title={`Sửa trạng thái tham gia — ${participant?.user_name || `User #${participant?.user_id}`}`}
      open={open}
      onCancel={onClose}
      onOk={() => form.submit()}
      confirmLoading={loading}
      okText="Lưu thay đổi"
      cancelText="Hủy"
      destroyOnClose
    >
      <Form form={form} layout="vertical" onFinish={handleFinish} className="mt-4">
        <Form.Item
          name="attendance_status"
          label="Trạng thái hiện diện"
          rules={[{ required: true, message: 'Vui lòng chọn trạng thái hiện diện' }]}
        >
          <Select
            placeholder="Chọn trạng thái hiện diện"
            onChange={handleAttendanceStatusChange}
          >
            {ATTENDANCE_STATUS_OPTIONS.map((opt) => (
              <Select.Option key={opt.value} value={opt.value}>
                {opt.label}
              </Select.Option>
            ))}
          </Select>
        </Form.Item>

        <Form.Item
          name="punctuality_status"
          label="Đánh giá chuyên cần"
          rules={[{ required: true, message: 'Vui lòng chọn đánh giá chuyên cần' }]}
        >
          <Select placeholder="Chọn đánh giá chuyên cần">
            {allowedPunctualityOptions.map((value) => (
              <Select.Option key={value} value={value}>
                {PUNCTUALITY_LABELS[value]}
              </Select.Option>
            ))}
          </Select>
        </Form.Item>

        <Form.Item name="check_in_at" label="Thời gian Check-in (Tùy chọn)">
          <DatePicker
            showTime
            format="DD/MM/YYYY HH:mm:ss"
            className="w-full"
            placeholder="Chọn thời gian check-in"
            disabled={isCheckInDisabled}
          />
        </Form.Item>

        <Form.Item name="check_out_at" label="Thời gian Check-out (Tùy chọn)">
          <DatePicker
            showTime
            format="DD/MM/YYYY HH:mm:ss"
            className="w-full"
            placeholder="Chọn thời gian check-out"
            disabled={isCheckOutDisabled}
          />
        </Form.Item>
      </Form>
    </Modal>
  );
};
