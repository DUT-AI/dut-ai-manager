import React, { useEffect, useMemo, useState } from 'react';
import { Modal, Form, Select, DatePicker, TimePicker, Input, Grid, Tag, Alert } from 'antd';
import dayjs, { type Dayjs } from 'dayjs';
import { useHomeworks } from '@/features/homework/hooks/useHomeworks';
import type { Homework } from '@/features/homework/types/homework.types';
import { useMeetings, useUpcomingMeetingsWithSeats } from '@/features/meeting';
import type {
    PermissionRequestCreate,
    PermissionRequestResponse,
} from '@/features/activity/types/activity.types';
import type { MeetingResponse } from '@/features/meeting/types/meeting.types';

const { Option } = Select;
const { TextArea } = Input;

interface PermissionFormModalProps {
    isOpen: boolean;
    editingItem: PermissionRequestResponse | null;
    confirmLoading: boolean;
    onClose: () => void;
    onSubmit: (values: PermissionRequestCreate) => Promise<void>;
}

interface PermissionFormValues {
    category: PermissionRequestCreate['category'];
    note: string;
    homework_id?: number;
    meeting_id?: number;
    old_meeting_id?: number;
    start_time?: Dayjs | null;
}

const buildLateArrivalTime = (meeting: MeetingResponse | undefined, timeValue: Dayjs): Dayjs => {
    if (!meeting?.start_time) return timeValue;
    return dayjs(meeting.start_time)
        .hour(timeValue.hour())
        .minute(timeValue.minute())
        .second(timeValue.second() || 0)
        .millisecond(0);
};

const extractApiErrorMessage = (error: unknown): string | null => {
    const err = error as {
        errorFields?: unknown;
        response?: { data?: { message?: string; detail?: string } };
        message?: string;
    };
    if (err?.errorFields) return null;
    const raw = err?.response?.data?.message || err?.response?.data?.detail || err?.message;
    return typeof raw === 'string' && raw.trim() ? raw : 'Thao tác thất bại. Vui lòng thử lại.';
};

export const PermissionFormModal: React.FC<PermissionFormModalProps> = ({
    isOpen,
    editingItem,
    confirmLoading,
    onClose,
    onSubmit,
}) => {
    const screens = Grid.useBreakpoint();
    const [form] = Form.useForm<PermissionFormValues>();
    const [submitError, setSubmitError] = useState<string | null>(null);

    // Chỉ kích hoạt query khi modal thực sự mở
    const { data: homeworksData } = useHomeworks({ enabled: isOpen });
    const homeworks: Homework[] = homeworksData || [];
    const { data: meetingsResult } = useMeetings({ enabled: isOpen });
    const meetings = useMemo(() => meetingsResult?.data ?? [], [meetingsResult?.data]);
    const { data: upcomingMeetings = [] } = useUpcomingMeetingsWithSeats(undefined, isOpen);

    const eligibleMeetings = useMemo(
        () => meetings.filter((m) => m.start_time && dayjs().isBefore(dayjs(m.start_time))),
        [meetings],
    );
    const eligibleUpcomingMeetings = useMemo(
        () => upcomingMeetings.filter((m) => m.start_time && dayjs().isBefore(dayjs(m.start_time))),
        [upcomingMeetings],
    );

    const displayedMeetings = editingItem ? meetings : eligibleMeetings;
    const displayedUpcomingMeetings = editingItem ? upcomingMeetings : eligibleUpcomingMeetings;
    const joinableUpcomingMeetings = useMemo(
        () => displayedUpcomingMeetings.filter((m) => !m.is_participating),
        [displayedUpcomingMeetings],
    );

    useEffect(() => {
        if (isOpen) {
            if (editingItem) {
                form.setFieldsValue({
                    category: editingItem.category,
                    note: editingItem.note,
                    homework_id: editingItem.homework_id ?? undefined,
                    meeting_id: editingItem.meeting_id ?? undefined,
                    old_meeting_id: editingItem.old_meeting_id ?? undefined,
                    start_time: editingItem.start_time ? dayjs(editingItem.start_time) : null,
                });
            } else {
                form.resetFields();
                form.setFieldsValue({
                    category: 'ABSENCE',
                });
            }
        }
    }, [isOpen, editingItem, form]);

    const handleClose = () => {
        setSubmitError(null);
        onClose();
    };

    const validateLateArrival = (
        meetingId: number | undefined,
        timeValue: Dayjs | null | undefined,
    ): string | null => {
        if (!meetingId || !timeValue) return null;
        const meeting = meetings.find((m) => m.id === meetingId);
        if (!meeting?.start_time || !meeting?.end_time) return null;
        const meetingStart = dayjs(meeting.start_time);
        const meetingEnd = dayjs(meeting.end_time);
        const arrival = buildLateArrivalTime(meeting, timeValue);
        if (!arrival.isAfter(meetingStart)) {
            return `Giờ dự kiến đến phải sau giờ bắt đầu (${meetingStart.format('HH:mm')})!`;
        }
        if (arrival.isAfter(meetingEnd)) {
            return `Giờ dự kiến đến không được vượt quá giờ kết thúc (${meetingEnd.format('HH:mm')})!`;
        }
        return null;
    };

    const handleOk = async () => {
        setSubmitError(null);
        try {
            const values = await form.validateFields();

            if (values.category === 'CHANGE_MEETING') {
                if (values.old_meeting_id && values.old_meeting_id === values.meeting_id) {
                    form.setFields([
                        {
                            name: 'meeting_id',
                            errors: ['Không thể đổi sang cùng một buổi họp!'],
                        },
                    ]);
                    return;
                }
            }

            if (values.category === 'LATE') {
                const lateError = validateLateArrival(values.meeting_id, values.start_time);
                if (lateError) {
                    form.setFields([{ name: 'start_time', errors: [lateError] }]);
                    return;
                }
            }

            let finalStartTime: string | undefined = undefined;
            if (values.start_time) {
                if (values.category === 'POSTPONE') {
                    finalStartTime = values.start_time.toISOString();
                } else if (values.category === 'LATE' && values.meeting_id) {
                    const meeting = meetings.find((m) => m.id === values.meeting_id);
                    finalStartTime = buildLateArrivalTime(meeting, values.start_time).toISOString();
                } else {
                    finalStartTime = values.start_time.toISOString();
                }
            }

            const formattedValues: PermissionRequestCreate = {
                category: values.category,
                note: values.note,
                homework_id: values.homework_id ? Number(values.homework_id) : undefined,
                start_time: values.category === 'CHANGE_MEETING' || values.category === 'JOIN_MEETING' ? undefined : finalStartTime,
                old_meeting_id:
                    values.category === 'CHANGE_MEETING'
                        ? values.old_meeting_id
                            ? Number(values.old_meeting_id)
                            : undefined
                        : undefined,
                meeting_id: values.meeting_id ? Number(values.meeting_id) : undefined,
            };

            await onSubmit(formattedValues);
            setSubmitError(null);
            form.resetFields();
        } catch (err: unknown) {
            const apiError = extractApiErrorMessage(err);
            if (apiError) {
                setSubmitError(apiError);
            }
        }
    };

    return (
        <Modal
            title={editingItem ? 'Chỉnh sửa Đơn xin phép' : 'Tạo Đơn xin phép mới'}
            open={isOpen}
            onCancel={handleClose}
            onOk={handleOk}
            centered
            confirmLoading={confirmLoading}
            destroyOnHidden
            okText={editingItem ? 'Lưu thay đổi' : 'Gửi đơn'}
            cancelText="Hủy"
            width={screens.md ? 500 : '100%'}
        >
            <Form
                form={form}
                layout="vertical"
                className="mt-6"
                onValuesChange={() => {
                    if (submitError) setSubmitError(null);
                }}
            >
                {submitError && (
                    <Alert
                        type="error"
                        showIcon
                        closable
                        message={submitError}
                        onClose={() => setSubmitError(null)}
                        className="mb-4"
                    />
                )}

                <Form.Item name="category" label="Loại đơn" rules={[{ required: true }]}>
                    <Select onChange={() => form.setFieldsValue({ homework_id: undefined, meeting_id: undefined, old_meeting_id: undefined, start_time: undefined })}>
                        <Option value="ABSENCE">Vắng sinh hoạt</Option>
                        <Option value="LATE">Đi trễ sinh hoạt</Option>
                        <Option value="POSTPONE">Tạm hoãn bài tập</Option>
                        <Option value="CHANGE_MEETING">Đổi buổi sinh hoạt</Option>
                        <Option value="JOIN_MEETING">Xin tham gia buổi sinh hoạt</Option>
                        <Option value="OTHER">Khác</Option>
                    </Select>
                </Form.Item>

                <Form.Item
                    noStyle
                    shouldUpdate={(prevValues, currentValues) => prevValues.category !== currentValues.category}
                >
                    {({ getFieldValue }) => {
                        const category = getFieldValue('category');
                        if (category === 'POSTPONE') {
                            return (
                                <Form.Item
                                    name="homework_id"
                                    label="Bài tập"
                                    rules={[{ required: true, message: 'Vui lòng chọn bài tập!' }]}
                                >
                                    <Select placeholder="Chọn bài tập">
                                        {homeworks.map((hw) => (
                                            <Option key={hw.id} value={hw.id}>{hw.title}</Option>
                                        ))}
                                    </Select>
                                </Form.Item>
                            );
                        }
                        if (category === 'ABSENCE') {
                            return (
                                <>
                                    {!editingItem && meetings.length === 0 && (
                                        <Alert
                                            type="info"
                                            showIcon
                                            message="Hiện không có buổi sinh hoạt nào để chọn."
                                            className="mb-3"
                                        />
                                    )}
                                    <Form.Item
                                        name="meeting_id"
                                        label="Buổi sinh hoạt"
                                        rules={[{ required: true, message: 'Vui lòng chọn buổi sinh hoạt!' }]}
                                        extra={!editingItem ? 'Có thể chọn cả các buổi sinh hoạt đã bắt đầu hoặc đã kết thúc.' : undefined}
                                    >
                                        <Select
                                            showSearch
                                            optionFilterProp="children"
                                            placeholder="Chọn buổi sinh hoạt"
                                            notFoundContent={
                                                <div className="py-3 text-center text-gray-400 text-xs">
                                                    Không có buổi sinh hoạt nào.
                                                </div>
                                            }
                                        >
                                            {meetings.map((m) => (
                                                <Option key={m.id} value={m.id}>
                                                    {m.title} ({dayjs(m.start_time).format('DD/MM/YYYY HH:mm')})
                                                </Option>
                                            ))}
                                        </Select>
                                    </Form.Item>
                                </>
                            );
                        }
                        if (category === 'LATE') {
                            return (
                                <>
                                    {!editingItem && displayedMeetings.length === 0 && (
                                        <Alert
                                            type="info"
                                            showIcon
                                            message="Hiện không có buổi sinh hoạt nào sắp diễn ra (đơn xin đi trễ phải được nộp trước giờ bắt đầu)."
                                            className="mb-3"
                                        />
                                    )}
                                    <Form.Item
                                        name="meeting_id"
                                        label="Buổi sinh hoạt"
                                        rules={[{ required: true, message: 'Vui lòng chọn buổi sinh hoạt!' }]}
                                        extra={!editingItem ? 'Chỉ hiển thị các buổi sinh hoạt chưa bắt đầu.' : undefined}
                                    >
                                        <Select
                                            placeholder="Chọn buổi sinh hoạt"
                                            notFoundContent={
                                                <div className="py-3 text-center text-gray-400 text-xs">
                                                    Không có buổi sinh hoạt nào chưa bắt đầu.
                                                </div>
                                            }
                                        >
                                            {displayedMeetings.map((m) => (
                                                <Option key={m.id} value={m.id}>
                                                    {m.title} ({dayjs(m.start_time).format('DD/MM/YYYY HH:mm')})
                                                </Option>
                                            ))}
                                        </Select>
                                    </Form.Item>
                                </>
                            );
                        }
                        if (category === 'JOIN_MEETING') {
                            return (
                                <>
                                    {!editingItem && joinableUpcomingMeetings.length === 0 && (
                                        <Alert
                                            type="info"
                                            showIcon
                                            message="Hiện không có buổi sinh hoạt nào sắp diễn ra mà bạn chưa tham gia."
                                            className="mb-3"
                                        />
                                    )}
                                    <Form.Item
                                        name="meeting_id"
                                        label="Buổi sinh hoạt muốn tham gia"
                                        rules={[{ required: true, message: 'Vui lòng chọn buổi sinh hoạt muốn tham gia!' }]}
                                        extra="Chỉ hiển thị các buổi sinh hoạt chưa bắt đầu mà bạn chưa có tên trong danh sách tham gia."
                                    >
                                        <Select
                                            placeholder="Chọn buổi sinh hoạt sắp tới"
                                            notFoundContent={
                                                <div className="py-3 text-center text-gray-400 text-xs">
                                                    Không có buổi sinh hoạt nào sắp tới (chưa bắt đầu).
                                                </div>
                                            }
                                        >
                                            {joinableUpcomingMeetings.map((m) => (
                                                <Option key={m.id} value={m.id} disabled={m.is_full}>
                                                    <div className="flex items-center justify-between">
                                                        <span>{m.title} ({dayjs(m.start_time).format('DD/MM/YYYY HH:mm')})</span>
                                                        <Tag color={m.is_full ? 'error' : 'success'} className="ml-2 mr-0 font-medium text-xs">
                                                            {m.is_full ? 'Hết chỗ' : `Còn ${m.available_seats}/${m.max_seats} chỗ`}
                                                        </Tag>
                                                    </div>
                                                </Option>
                                            ))}
                                        </Select>
                                    </Form.Item>
                                </>
                            );
                        }
                        if (category === 'CHANGE_MEETING') {
                            return (
                                <>
                                    {!editingItem && displayedMeetings.length === 0 && (
                                        <Alert
                                            type="info"
                                            showIcon
                                            message="Hiện không có buổi sinh hoạt nào sắp diễn ra để đổi ca (cả buổi cũ và buổi đích phải chưa bắt đầu)."
                                            className="mb-3"
                                        />
                                    )}
                                    <Form.Item
                                        name="old_meeting_id"
                                        label="Buổi sinh hoạt hiện tại"
                                        rules={[{ required: true, message: 'Vui lòng chọn buổi sinh hoạt hiện tại!' }]}
                                        tooltip="Chọn buổi sinh hoạt bạn đang tham gia cần đổi sang ca khác"
                                        extra={!editingItem ? 'Chỉ hiển thị các buổi sinh hoạt chưa bắt đầu.' : undefined}
                                    >
                                        <Select
                                            placeholder="Chọn buổi sinh hoạt hiện tại"
                                            notFoundContent={
                                                <div className="py-3 text-center text-gray-400 text-xs">
                                                    Không có buổi sinh hoạt nào chưa bắt đầu.
                                                </div>
                                            }
                                        >
                                            {displayedMeetings.map((m) => (
                                                <Option key={m.id} value={m.id}>
                                                    {m.title} ({dayjs(m.start_time).format('DD/MM/YYYY HH:mm')})
                                                </Option>
                                            ))}
                                        </Select>
                                    </Form.Item>

                                    <Form.Item
                                        name="meeting_id"
                                        label="Buổi sinh hoạt đích (chuyển đến)"
                                        rules={[{ required: true, message: 'Vui lòng chọn buổi sinh hoạt đích!' }]}
                                        extra="Chỉ có thể đổi sang các buổi sinh hoạt diễn ra trong tương lai (chưa bắt đầu)."
                                    >
                                        <Select
                                            placeholder="Chọn buổi sinh hoạt sắp tới"
                                            notFoundContent={
                                                <div className="py-3 text-center text-gray-400 text-xs">
                                                    Không có buổi sinh hoạt nào sắp tới (chưa bắt đầu).
                                                </div>
                                            }
                                        >
                                            {displayedUpcomingMeetings.map((m) => (
                                                <Option key={m.id} value={m.id} disabled={m.is_full}>
                                                    <div className="flex items-center justify-between">
                                                        <span>{m.title} ({dayjs(m.start_time).format('DD/MM/YYYY HH:mm')})</span>
                                                        <Tag color={m.is_full ? 'error' : 'success'} className="ml-2 mr-0 font-medium text-xs">
                                                            {m.is_full ? 'Hết chỗ' : `Còn ${m.available_seats}/${m.max_seats} chỗ`}
                                                        </Tag>
                                                    </div>
                                                </Option>
                                            ))}
                                        </Select>
                                    </Form.Item>
                                </>
                            );
                        }
                        return null;
                    }}
                </Form.Item>

                <Form.Item
                    noStyle
                    shouldUpdate={(prevValues, currentValues) => prevValues.category !== currentValues.category}
                >
                    {({ getFieldValue }) => {
                        const category = getFieldValue('category');
                        if (category === 'ABSENCE' || category === 'OTHER' || category === 'CHANGE_MEETING' || category === 'JOIN_MEETING') return null;

                        if (category === 'POSTPONE') {
                            return (
                                <Form.Item
                                    name="start_time"
                                    label="Deadline mới (ngày và giờ)"
                                    rules={[
                                        { required: true, message: 'Vui lòng chọn deadline mới!' },
                                        ({ getFieldValue: getField }) => ({
                                            validator(_, value) {
                                                const hwId = getField('homework_id');
                                                if (value && hwId) {
                                                    const homework = homeworks.find((h) => h.id === hwId);
                                                    if (homework) {
                                                        const deadline = dayjs(homework.deadline);
                                                        const diffDays = value.diff(deadline, 'day', true);
                                                        if (diffDays > 4) {
                                                            return Promise.reject(new Error('Thời gian hoãn không được quá 4 ngày!'));
                                                        }
                                                        if (diffDays < 0) {
                                                            return Promise.reject(new Error('Hạn mới phải sau deadline gốc!'));
                                                        }
                                                    }
                                                }
                                                return Promise.resolve();
                                            },
                                        }),
                                    ]}
                                >
                                    <DatePicker
                                        showTime
                                        format="DD/MM/YYYY HH:mm"
                                        className="w-full"
                                        placeholder="Chọn ngày và giờ"
                                    />
                                </Form.Item>
                            );
                        }
                        if (category === 'LATE') {
                            return (
                                <Form.Item
                                    name="start_time"
                                    label="Giờ có mặt trễ nhất"
                                    dependencies={['meeting_id']}
                                    rules={[
                                        { required: true, message: 'Vui lòng chọn giờ dự kiến đến!' },
                                        ({ getFieldValue: getField }) => ({
                                            validator(_, value) {
                                                const lateError = validateLateArrival(getField('meeting_id'), value);
                                                return lateError ? Promise.reject(new Error(lateError)) : Promise.resolve();
                                            },
                                        }),
                                    ]}
                                >
                                    <TimePicker format="HH:mm" className="w-full" />
                                </Form.Item>
                            );
                        }

                        return (
                            <Form.Item name="start_time" label="Giờ bắt đầu" rules={[{ required: true }]}>
                                <TimePicker format="HH:mm" className="w-full" />
                            </Form.Item>
                        );
                    }}
                </Form.Item>

                <Form.Item
                    name="note"
                    label="Lý do/Ghi chú"
                    rules={[{ required: true, message: 'Vui lòng nhập lý do!' }]}
                >
                    <TextArea rows={4} placeholder="Mô tả chi tiết lý do..." />
                </Form.Item>
            </Form>
        </Modal>
    );
};
