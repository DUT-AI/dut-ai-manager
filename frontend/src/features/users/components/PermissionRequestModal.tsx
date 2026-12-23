import { useEffect, useMemo, useState } from 'react';
import { Modal, Form, Select, TimePicker, Input, Alert, Tag } from 'antd';
import type { Dayjs } from 'dayjs';
import dayjs from 'dayjs';
import type {
    PermissionRequestCreate,
    PermissionRequestResponse,
} from '@/features/activity/types/activity.types';
import type { Homework } from '@/features/homework/types/homework.types';
import { useUpcomingMeetingsWithSeats } from '@/features/meeting';
import type { MeetingResponse } from '@/features/meeting/types/meeting.types';

const { Option } = Select;
const { TextArea } = Input;

interface Props {
    open: boolean;
    editingItem: PermissionRequestResponse | null;
    initialDate: Dayjs;
    homeworks: Homework[];
    meetings: MeetingResponse[];
    onSubmit: (values: PermissionRequestCreate) => void | Promise<void>;
    onCancel: () => void;
}

interface PermissionRequestFormValues {
    category: PermissionRequestCreate['category'];
    note: string;
    homework_id?: number;
    meeting_id?: number;
    old_meeting_id?: number;
    start_time?: Dayjs | null;
}

const buildLateArrivalTime = (
    meeting: MeetingResponse | undefined,
    timeValue: Dayjs,
    fallbackDate: Dayjs,
): Dayjs => {
    const baseDate = meeting?.start_time ? dayjs(meeting.start_time) : fallbackDate;
    return baseDate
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

export const PermissionRequestModal = ({
    open,
    editingItem,
    initialDate,
    homeworks,
    meetings,
    onSubmit,
    onCancel,
}: Props) => {
    const [form] = Form.useForm<PermissionRequestFormValues>();
    const [submitError, setSubmitError] = useState<string | null>(null);

    const eligibleMeetings = useMemo(
        () => (meetings || []).filter((m) => m.start_time && dayjs().isBefore(dayjs(m.start_time))),
        [meetings],
    );
    const displayedMeetings = editingItem ? (meetings || []) : eligibleMeetings;

    const { data: upcomingMeetings = [] } = useUpcomingMeetingsWithSeats(undefined, open);
    const joinableUpcomingMeetings = useMemo(() => {
        const base = editingItem
            ? upcomingMeetings
            : upcomingMeetings.filter((m) => m.start_time && dayjs().isBefore(dayjs(m.start_time)));
        return base.filter((m) => !m.is_participating);
    }, [upcomingMeetings, editingItem]);

    useEffect(() => {
        if (open) {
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
                form.setFieldsValue({ start_time: initialDate });
            }
        }
    }, [open, editingItem, initialDate, form]);

    const handleCancel = () => {
        setSubmitError(null);
        onCancel();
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
        const arrival = buildLateArrivalTime(meeting, timeValue, initialDate);
        if (!arrival.isAfter(meetingStart)) {
            return `Giờ dự kiến đến phải sau giờ bắt đầu (${meetingStart.format('HH:mm')})!`;
        }
        if (arrival.isAfter(meetingEnd)) {
            return `Giờ dự kiến đến không được vượt quá giờ kết thúc (${meetingEnd.format('HH:mm')})!`;
        }
        return null;
    };

    const handleFinish = async (values: PermissionRequestFormValues) => {
        setSubmitError(null);

        if (values.category === 'CHANGE_MEETING' && values.old_meeting_id && values.old_meeting_id === values.meeting_id) {
            form.setFields([
                {
                    name: 'meeting_id',
                    errors: ['Không thể đổi sang cùng một buổi họp!'],
                },
            ]);
            return;
        }

        if (values.category === 'LATE') {
            const lateError = validateLateArrival(values.meeting_id, values.start_time);
            if (lateError) {
                form.setFields([{ name: 'start_time', errors: [lateError] }]);
                return;
            }
        }

        let finalStartTime: string | undefined = undefined;
        if (values.start_time && values.category !== 'CHANGE_MEETING' && values.category !== 'JOIN_MEETING') {
            const timeDayjs = dayjs(values.start_time);
            const meeting =
                values.category === 'LATE' && values.meeting_id
                    ? meetings.find((m) => m.id === values.meeting_id)
                    : undefined;
            finalStartTime = buildLateArrivalTime(meeting, timeDayjs, initialDate).toISOString();
        }

        const formattedValues: PermissionRequestCreate = {
            category: values.category,
            note: values.note,
            homework_id: values.homework_id,
            meeting_id: values.meeting_id,
            old_meeting_id: values.category === 'CHANGE_MEETING' ? values.old_meeting_id : undefined,
            start_time: finalStartTime,
        };

        try {
            await onSubmit(formattedValues);
            setSubmitError(null);
        } catch (err: unknown) {
            const apiError = extractApiErrorMessage(err);
            if (apiError) {
                setSubmitError(apiError);
            }
        }
    };

    return (
        <Modal
            title={editingItem ? 'Sửa đơn xin phép' : 'Tạo đơn xin phép'}
            open={open}
            onCancel={handleCancel}
            onOk={form.submit}
            destroyOnHidden
        >
            <Form
                form={form}
                layout="vertical"
                onFinish={handleFinish}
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

                <Form.Item name="category" label="Loại" rules={[{ required: true }]}>
                    <Select
                        onChange={() =>
                            form.setFieldsValue({
                                homework_id: undefined,
                                meeting_id: undefined,
                                old_meeting_id: undefined,
                            })
                        }
                    >
                        <Option value="ABSENCE">Vắng sinh hoạt</Option>
                        <Option value="POSTPONE">Tạm hoãn bài tập</Option>
                        <Option value="LATE">Đi trễ sinh hoạt</Option>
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
                                <Form.Item name="homework_id" label="Bài tập" rules={[{ required: true, message: 'Vui lòng chọn bài tập!' }]}>
                                    <Select placeholder="Chọn bài tập">
                                        {(homeworks || []).map((hw) => (
                                            <Option key={hw.id} value={hw.id}>{hw.title}</Option>
                                        ))}
                                    </Select>
                                </Form.Item>
                            );
                        }
                        if (category === 'ABSENCE') {
                            return (
                                <>
                                    {!editingItem && (meetings || []).length === 0 && (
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
                                            {(meetings || []).map((m) => (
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
                                        extra={!editingItem ? 'Chỉ hiển thị các buổi sinh hoạt chưa bắt đầu.' : undefined}
                                    >
                                        <Select
                                            placeholder="Chọn buổi sinh hoạt đích"
                                            notFoundContent={
                                                <div className="py-3 text-center text-gray-400 text-xs">
                                                    Không có buổi sinh hoạt nào chưa bắt đầu.
                                                </div>
                                            }
                                        >
                                            {displayedMeetings.map((m) => (
                                                <Option key={m.id} value={m.id}>
                                                    <span>{m.title} ({dayjs(m.start_time).format('DD/MM/YYYY HH:mm')})</span>
                                                    <Tag color="blue" className="ml-2 mr-0 text-xs">
                                                        {dayjs(m.start_time).format('HH:mm')} - {dayjs(m.end_time).format('HH:mm')}
                                                    </Tag>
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

                <div className="grid grid-cols-1 gap-4">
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
                                        label="Hạn chót mới"
                                        rules={[
                                            { required: true, message: 'Vui lòng chọn thời gian!' },
                                            ({ getFieldValue: getFieldValueForm }) => ({
                                                validator(_, value) {
                                                    const hwId = getFieldValueForm('homework_id');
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
                                        <TimePicker format="HH:mm" className="w-full" />
                                    </Form.Item>
                                );
                            }

                            if (category === 'LATE') {
                                return (
                                    <Form.Item
                                        name="start_time"
                                        label="Giờ dự kiến đến"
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
                                <Form.Item name="start_time" label="Thời gian / Hạn chót" rules={[{ required: true, message: 'Vui lòng chọn thời gian!' }]}>
                                    <TimePicker format="HH:mm" className="w-full" />
                                </Form.Item>
                            );
                        }}
                    </Form.Item>
                </div>
                <Form.Item name="note" label="Lý do / Ghi chú" rules={[{ required: true, message: 'Vui lòng nhập lý do!' }]}>
                    <TextArea rows={3} />
                </Form.Item>
            </Form>
        </Modal>
    );
};
