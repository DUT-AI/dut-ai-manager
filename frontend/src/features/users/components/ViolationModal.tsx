import { Modal, Form, Select, DatePicker, Input } from 'antd';
import type { Dayjs } from 'dayjs';
import dayjs from 'dayjs';
import type { ViolationCreate, ViolationResponse, ViolationUpdate } from '@/features/violations/types/violation.types';
import { useUserOptions } from '@/features/users';

const { Option } = Select;
const { TextArea } = Input;

export type ViolationSubmitValues = ViolationCreate | (ViolationUpdate & { user_id?: number });

interface ViolationFormValues {
    user_id?: number;
    user_ids?: number[];
    reason: string;
    date: Dayjs;
}

interface Props {
    open: boolean;
    editingItem: ViolationResponse | null;
    initialDate: Dayjs;
    onSubmit: (values: ViolationSubmitValues) => void;
    onCancel: () => void;
}

export const ViolationModal = ({ open, editingItem, initialDate, onSubmit, onCancel }: Props) => {
    const [form] = Form.useForm<ViolationFormValues>();
    const { data: users = [] } = useUserOptions();

    const initialValues = editingItem ? {
        user_id: editingItem.user_id,
        reason: editingItem.reason,
        date: dayjs(editingItem.date),
    } : { date: initialDate };

    const handleFinish = (values: ViolationFormValues) => {
        if (editingItem) {
            // For edit we typically update existing violation, no change to user_id usually.
            // But we pass what we have.
            const formattedValues: ViolationSubmitValues = {
                user_id: values.user_id,
                reason: values.reason,
                date: values.date.toISOString(),
            };
            onSubmit(formattedValues);
        } else {
            const formattedValues: ViolationSubmitValues = {
                user_ids: values.user_ids ?? [],
                reason: values.reason,
                date: values.date.toISOString(),
            };
            onSubmit(formattedValues);
        }
    };

    return (
        <Modal
            title={editingItem ? "Sửa vi phạm" : "Ghi nhận vi phạm"}
            open={open}
            onCancel={onCancel}
            onOk={form.submit}
            destroyOnClose
        >
            <Form form={form} initialValues={initialValues} layout="vertical" onFinish={handleFinish}>
                {editingItem ? (
                    <Form.Item name="user_id" label="Thành viên" rules={[{ required: true, message: 'Vui lòng chọn thành viên!' }]}>
                        <Select
                            disabled
                            showSearch
                            placeholder="Chọn thành viên"
                            optionFilterProp="children"
                            filterOption={(input, option) =>
                                String(option?.children ?? '').toLowerCase().includes(input.toLowerCase())
                            }
                        >
                            {users.map(u => (
                                <Option key={u.id} value={u.id}>{u.name} ({u.email})</Option>
                            ))}
                        </Select>
                    </Form.Item>
                ) : (
                    <Form.Item name="user_ids" label="Thành viên" rules={[{ required: true, message: 'Vui lòng chọn thành viên!' }]}>
                        <Select
                            mode="multiple"
                            showSearch
                            placeholder="Chọn thành viên"
                            optionFilterProp="children"
                            filterOption={(input, option) =>
                                String(option?.children ?? '').toLowerCase().includes(input.toLowerCase())
                            }
                        >
                            {users.map(u => (
                                <Option key={u.id} value={u.id}>{u.name} ({u.email})</Option>
                            ))}
                        </Select>
                    </Form.Item>
                )}
                <Form.Item name="date" label="Ngày & Giờ" rules={[{ required: true, message: 'Vui lòng chọn thời gian!' }]}>
                    <DatePicker showTime format="DD/MM/YYYY HH:mm" className="w-full" />
                </Form.Item>
                <Form.Item name="reason" label="Lý do vi phạm" rules={[{ required: true, message: 'Vui lòng nhập lý do vi phạm!' }]}>
                    <TextArea rows={3} />
                </Form.Item>
            </Form>
        </Modal>
    );
};
