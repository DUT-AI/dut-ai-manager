import { Modal, Form, Select, DatePicker, Input } from 'antd';
import type { Dayjs } from 'dayjs';
import type { ViolationCreate } from '@/features/violations/types/violation.types';
import { useUserOptions } from '@/features/users';

const { Option } = Select;
const { TextArea } = Input;

interface ViolationFormValues {
    user_ids?: number[];
    reason: string;
    occurred_at: Dayjs;
}

interface Props {
    open: boolean;
    initialDate: Dayjs;
    onSubmit: (values: ViolationCreate) => void;
    onCancel: () => void;
}

export const ViolationModal = ({ open, initialDate, onSubmit, onCancel }: Props) => {
    const [form] = Form.useForm<ViolationFormValues>();
    const { data: users = [] } = useUserOptions();

    const handleFinish = (values: ViolationFormValues) => {
        onSubmit({
            user_ids: values.user_ids ?? [],
            reason: values.reason,
            occurred_at: values.occurred_at.toISOString(),
        });
    };

    return (
        <Modal
            title="Ghi nhận vi phạm"
            open={open}
            onCancel={onCancel}
            onOk={form.submit}
            destroyOnClose
        >
            <Form form={form} initialValues={{ occurred_at: initialDate }} layout="vertical" onFinish={handleFinish}>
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
                <Form.Item name="occurred_at" label="Ngày & Giờ" rules={[{ required: true, message: 'Vui lòng chọn thời gian!' }]}>
                    <DatePicker showTime format="DD/MM/YYYY HH:mm" className="w-full" />
                </Form.Item>
                <Form.Item name="reason" label="Lý do vi phạm" rules={[{ required: true, message: 'Vui lòng nhập lý do vi phạm!' }]}>
                    <TextArea rows={3} />
                </Form.Item>
            </Form>
        </Modal>
    );
};
