import { Modal, Form, Select, DatePicker, InputNumber, Input } from 'antd';
import type { Dayjs } from 'dayjs';
import dayjs from 'dayjs';
import { BonusPointType, BONUS_POINT_TYPE_LABELS, type BonusPointResponse } from '@/features/activity/types/activity.types';
import { useUserOptions } from '@/features/users';

const { Option } = Select;
const { TextArea } = Input;

export interface BonusPointSubmitValues {
    user_id?: number;
    user_ids?: number[];
    type: BonusPointType;
    points: number;
    reason: string;
    date: string;
}

interface BonusPointFormValues {
    user_id?: number;
    user_ids?: number[];
    type: BonusPointType;
    points: number;
    reason: string;
    date: Dayjs;
}

interface Props {
    open: boolean;
    editingItem: BonusPointResponse | null;
    initialDate: Dayjs;
    onSubmit: (values: BonusPointSubmitValues) => void;
    onCancel: () => void;
}

export const BonusPointModal = ({ open, editingItem, initialDate, onSubmit, onCancel }: Props) => {
    const [form] = Form.useForm<BonusPointFormValues>();
    const { data: users = [] } = useUserOptions();

    const initialValues = editingItem ? {
        user_id: editingItem.user_id ?? editingItem.owner?.id,
        type: editingItem.type || BonusPointType.OTHER,
        points: editingItem.points,
        reason: editingItem.reason,
        date: dayjs(editingItem.date),
    } : {
        type: BonusPointType.OTHER,
        date: initialDate,
    };

    const handleFinish = (values: BonusPointFormValues) => {
        if (editingItem) {
            const formattedValues: BonusPointSubmitValues = {
                user_id: values.user_id,
                type: values.type,
                points: values.points,
                reason: values.reason,
                date: values.date.toISOString(),
            };
            onSubmit(formattedValues);
        } else {
            const formattedValues: BonusPointSubmitValues = {
                user_ids: values.user_ids,
                type: values.type,
                points: values.points,
                reason: values.reason,
                date: values.date.toISOString(),
            };
            onSubmit(formattedValues);
        }
    };

    return (
        <Modal
            title={editingItem ? "Sửa điểm cộng" : "Thêm điểm cộng"}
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
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <Form.Item name="type" label="Phân loại điểm cộng" rules={[{ required: true, message: 'Vui lòng chọn loại điểm cộng!' }]}>
                        <Select placeholder="Chọn loại điểm cộng">
                            <Option value={BonusPointType.CLUB_ACTIVITY}>
                                {BONUS_POINT_TYPE_LABELS[BonusPointType.CLUB_ACTIVITY].label} (Thời gian tại Lab/CLB)
                            </Option>
                            <Option value={BonusPointType.OTHER}>
                                {BONUS_POINT_TYPE_LABELS[BonusPointType.OTHER].label} (Sinh hoạt, Khen thưởng...)
                            </Option>
                        </Select>
                    </Form.Item>
                    <Form.Item name="points" label="Điểm số" rules={[{ required: true, message: 'Vui lòng nhập điểm số!' }]}>
                        <InputNumber min={1} max={100} className="w-full" />
                    </Form.Item>
                </div>
                <Form.Item name="date" label="Ngày & Giờ" rules={[{ required: true, message: 'Vui lòng chọn thời gian!' }]}>
                    <DatePicker showTime format="DD/MM/YYYY HH:mm" className="w-full" />
                </Form.Item>
                <Form.Item name="reason" label="Lý do" rules={[{ required: true, message: 'Vui lòng nhập lý do!' }]}>
                    <TextArea rows={3} placeholder="Nhập lý do ghi nhận điểm cộng..." />
                </Form.Item>
            </Form>
        </Modal>
    );
};
