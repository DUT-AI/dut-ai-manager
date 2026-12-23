import { Modal, Form, Select, DatePicker, Input, type FormInstance } from 'antd';
import { useUserOptions } from '@/features/users';

const { Option } = Select;
const { TextArea } = Input;

interface ViolationFormModalProps {
    isOpen: boolean;
    onCancel: () => void;
    onFinish: (values: Record<string, unknown>) => void;
    loading: boolean;
    form: FormInstance;
    isMobile?: boolean;
}

const ViolationFormModal = ({
    isOpen,
    onCancel,
    onFinish,
    loading,
    form,
    isMobile
}: ViolationFormModalProps) => {
    const { data: users = [] } = useUserOptions();
    return (
        <Modal
            title="Ghi nhận Vi phạm mới"
            open={isOpen}
            onCancel={onCancel}
            onOk={() => form.submit()}
            centered
            confirmLoading={loading}
            destroyOnClose
            okText="Ghi nhận"
            cancelText="Hủy"
            width={isMobile ? '100%' : 500}
        >
            <Form form={form} layout="vertical" onFinish={onFinish} className="mt-6">
                <Form.Item name="user_ids" label="Thành viên vi phạm" rules={[{ required: true, message: 'Vui lòng chọn thành viên!' }]}>
                    <Select
                        mode="multiple"
                        showSearch
                        placeholder="Tìm kiếm thành viên"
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

                <Form.Item name="occurred_at" label="Thời gian vi phạm" rules={[{ required: true, message: 'Vui lòng chọn thời gian!' }]}>
                    <DatePicker showTime format="DD/MM/YYYY HH:mm" className="w-full" />
                </Form.Item>

                <Form.Item name="reason" label="Lý do vi phạm" rules={[{ required: true, message: 'Vui lòng nhập lý do!' }]}>
                    <TextArea rows={4} placeholder="Mô tả chi tiết vi phạm..." />
                </Form.Item>
            </Form>
        </Modal>
    );
};

export default ViolationFormModal;
