import { Modal, Form, Select, DatePicker, InputNumber, Input } from 'antd';
import type { Dayjs } from 'dayjs';
import type { BonusPointCreate } from '@/features/activity/types/activity.types';
import { useUserOptions } from '@/features/users';

const { Option } = Select;
const { TextArea } = Input;

export type BonusPointSubmitValues = BonusPointCreate;

interface BonusPointFormValues {
    user_ids?: number[];
    points: number;
    activity_type: string;
    reason: string;
    occurred_at: Dayjs;
}

interface Props {
    open: boolean;
    initialDate: Dayjs;
    onSubmit: (values: BonusPointSubmitValues) => void;
    onCancel: () => void;
}

const ACTIVITY_TYPES = [
    { value: 'CLUB_ACTIVITY', label: 'Hoạt động CLB / Lab' },
    { value: 'OTHER', label: 'Điểm cộng khác (sinh hoạt, khen thưởng...)' },
];

export const BonusPointModal = ({ open, initialDate, onSubmit, onCancel }: Props) => {
    const [form] = Form.useForm<BonusPointFormValues>();
    const { data: users = [] } = useUserOptions();

    const handleFinish = (values: BonusPointFormValues) => {
        onSubmit({
            user_ids: values.user_ids ?? [],
            points: values.points,
            activity_type: values.activity_type,
            reason: values.reason,
            occurred_at: values.occurred_at.toISOString(),
        });
    };

    return (
        <Modal
            title="Thêm điểm cộng"
            open={open}
            onCancel={onCancel}
            onOk={form.submit}
            destroyOnClose
        >
            <Form form={form} initialValues={{ activity_type: 'OTHER', occurred_at: initialDate }} layout="vertical" onFinish={handleFinish}>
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
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <Form.Item name="activity_type" label="Loại hoạt động" rules={[{ required: true, message: 'Vui lòng chọn loại hoạt động!' }]}>
                        <Select placeholder="Chọn loại hoạt động">
                            {ACTIVITY_TYPES.map((type) => (
                                <Option key={type.value} value={type.value}>{type.label}</Option>
                            ))}
                        </Select>
                    </Form.Item>
                    <Form.Item name="points" label="Điểm số" rules={[{ required: true, message: 'Vui lòng nhập điểm số!' }]}>
                        <InputNumber min={1} max={100} className="w-full" />
                    </Form.Item>
                </div>
                <Form.Item name="occurred_at" label="Ngày & Giờ" rules={[{ required: true, message: 'Vui lòng chọn thời gian!' }]}>
                    <DatePicker showTime format="DD/MM/YYYY HH:mm" className="w-full" />
                </Form.Item>
                <Form.Item name="reason" label="Lý do" rules={[{ required: true, message: 'Vui lòng nhập lý do!' }]}>
                    <TextArea rows={3} placeholder="Nhập lý do ghi nhận điểm cộng..." />
                </Form.Item>
            </Form>
        </Modal>
    );
};
