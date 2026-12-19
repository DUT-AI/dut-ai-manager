import { useState } from 'react';
import {
  Modal,
  Form,
  Select,
  DatePicker,
  Button,
  Divider,
  Table,
  Space,
  Typography,
  message,
  Alert,
  Input
} from 'antd';
import {
  HistoryOutlined,
  PlusOutlined,
  DeleteOutlined,
  EyeOutlined,
  CheckCircleOutlined
} from '@ant-design/icons';
import dayjs from 'dayjs';
import { useUserOptions } from '@/features/users';
import CurrencyInput from '@/components/CurrencyInput';
import { useTeams } from '@/features/teams';
import { useCreateMonthlyInvoices } from '@/features/billing/hooks/useBilling';
import { InvoiceItemType, FundCode } from '@/features/billing/types/billing.types';
import type { MonthlyInvoiceItemPreview } from '@/features/billing/types/billing.types';

const { Title, Text } = Typography;
const { Option } = Select;

interface CreateMonthlyInvoiceModalProps {
  open: boolean;
  onCancel: () => void;
  onSuccess: () => void;
}

const getErrorMessage = (error: unknown, fallback: string): string => {
  if (typeof error === 'object' && error !== null && 'response' in error) {
    const res = (error as { response?: { data?: { message?: unknown } } }).response;
    if (typeof res?.data?.message === 'string' && res.data.message) {
      return res.data.message;
    }
  }
  return fallback;
};

const CreateMonthlyInvoiceModal = ({ open, onCancel, onSuccess }: CreateMonthlyInvoiceModalProps) => {
  const [form] = Form.useForm();
  const { data: users = [] } = useUserOptions();
  const { data: teams = [] } = useTeams();
  const createMonthly = useCreateMonthlyInvoices();

  const [previewData, setPreviewData] = useState<MonthlyInvoiceItemPreview[]>([]);
  const [isPreviewing, setIsPreviewing] = useState(false);

  const selectedTeamId = Form.useWatch('team_id', form);
  const selectedUserIds: number[] = Form.useWatch('user_ids', form) || [];
  const currentTeam = (teams ?? []).find(t => t.id === selectedTeamId);
  const teamMemberIds = new Set((currentTeam?.members ?? []).map(m => m.user_id));
  const teamMembers = (currentTeam?.members ?? []).map(m => ({ id: m.user_id, name: m.user_name, email: m.email }));
  const otherUsers = (users ?? []).filter(u => !teamMemberIds.has(u.id));

  const handlePreview = async () => {
    try {
      const values = await form.validateFields();
      setIsPreviewing(true);

      const payload = {
        month: values.billing_period.month() + 1,
        year: values.billing_period.year(),
        fund_code: values.fund_code || FundCode.DUT_AI,
        team_id: values.team_id || undefined,
        user_ids: values.user_ids || [],
        violation_price: values.violation_price,
        fund_amount: values.fund_amount,
        extra_items: values.extra_items || [],
        execute: false
      };

      const response = await createMonthly.mutateAsync(payload);
      const data = response.data;
      const items = data && !Array.isArray(data) ? data.items : [];
      setPreviewData(items || []);
      message.success('Đã làm mới bản xem trước');
    } catch (error: unknown) {
      console.error(error);
      message.error(getErrorMessage(error, 'Có lỗi khi lấy bản xem trước'));
    } finally {
      setIsPreviewing(false);
    }
  };

  const handleExecute = async () => {
    try {
      const values = await form.validateFields();

      const payload = {
        month: values.billing_period.month() + 1,
        year: values.billing_period.year(),
        fund_code: values.fund_code || FundCode.DUT_AI,
        team_id: values.team_id || undefined,
        user_ids: values.user_ids || [],
        violation_price: values.violation_price,
        fund_amount: values.fund_amount,
        extra_items: values.extra_items || [],
        execute: true
      };

      await createMonthly.mutateAsync(payload);
      message.success('Đã tạo hóa đơn hàng loạt thành công');
      onSuccess();
      onCancel();
      form.resetFields();
      setPreviewData([]);
    } catch (error: unknown) {
      message.error(getErrorMessage(error, 'Có lỗi xảy ra khi tạo hóa đơn'));
    }
  };

  const columns = [
    {
      title: 'Thành viên',
      dataIndex: 'user_name',
      key: 'user_name',
      render: (name: string) => <Text strong>{name}</Text>
    },
    {
      title: 'Vi phạm',
      key: 'violations',
      render: (_: unknown, record: MonthlyInvoiceItemPreview) => (
        <Space direction="vertical" size={0}>
          <Text>{record.violation_count} lỗi</Text>
          <Text type="secondary" style={{ fontSize: 12 }}>({record.violation_amount.toLocaleString()} đ)</Text>
        </Space>
      )
    },
    {
      title: 'Tiền quỹ',
      dataIndex: 'fund_amount',
      key: 'fund_amount',
      render: (amount: number) => <span>{amount.toLocaleString()} đ</span>
    },
    {
      title: 'Tổng cộng',
      dataIndex: 'total_amount',
      key: 'total_amount',
      render: (amount: number) => <Text strong className="text-indigo-600">{amount.toLocaleString()} đ</Text>
    }
  ];

  return (
    <Modal
      title={
        <Space>
          <div className="bg-indigo-50 p-2 rounded-lg text-indigo-600">
            <HistoryOutlined className="text-xl" />
          </div>
          <Title level={4} className="mb-0!">Tạo hóa đơn tháng hàng loạt</Title>
        </Space>
      }
      open={open}
      onCancel={onCancel}
      width={900}
      footer={[
        <Button key="cancel" onClick={onCancel}>Hủy</Button>,
        <Button
          key="preview"
          icon={<EyeOutlined />}
          onClick={handlePreview}
          loading={isPreviewing}
        >
          Xem trước
        </Button>,
        <Button
          key="submit"
          type="primary"
          icon={<CheckCircleOutlined />}
          onClick={handleExecute}
          className="bg-indigo-600 border-none"
          loading={createMonthly.isPending}
        >
          Tạo {previewData.length > 0 ? `${previewData.length} hóa đơn` : ''}
        </Button>
      ]}
      centered
      destroyOnClose
    >
      <Form
        form={form}
        layout="vertical"
        initialValues={{
          billing_period: dayjs(),
          fund_code: FundCode.DUT_AI,
          violation_price: 20000,
          fund_amount: 50000,
          extra_items: []
        }}
        className="mt-4"
      >
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Form.Item
            name="fund_code"
            label="Nộp vào Quỹ / Tổ chức"
            rules={[{ required: true, message: 'Vui lòng chọn quỹ' }]}
          >
            <Select placeholder="Chọn quỹ thụ hưởng">
              <Option value={FundCode.DUT_AI}>DUT AI (Chính)</Option>
              <Option value={FundCode.DUT_MAKER}>DUT Maker (Chia sẻ)</Option>
            </Select>
          </Form.Item>

          <Form.Item
            name="team_id"
            label="Nhóm thành viên (Tùy chọn)"
            tooltip="Chọn nhóm để nạp nhanh thành viên nhóm đó"
          >
            <Select
              placeholder="Chọn nhóm để nạp người"
              showSearch
              allowClear
              optionFilterProp="children"
              onChange={(newTeamId) => {
                if (!newTeamId) return;
                const team = (teams ?? []).find(t => t.id === newTeamId);
                if (team && team.members && team.members.length > 0) {
                  form.setFieldsValue({ user_ids: team.members.map(m => m.user_id) });
                }
              }}
            >
              {(teams ?? []).map(t => (
                <Option key={t.id} value={t.id}>{t.team_name}</Option>
              ))}
            </Select>
          </Form.Item>

          <Form.Item
            name="billing_period"
            label="Kỳ hóa đơn (Tháng/Năm)"
            rules={[{ required: true, message: 'Vui lòng chọn kỳ hóa đơn' }]}
          >
            <DatePicker picker="month" className="w-full" format="MM/YYYY" placeholder="Chọn tháng/năm" />
          </Form.Item>
        </div>

        <Form.Item
          name="user_ids"
          label={
            <div className="flex justify-between items-center w-full">
              <span>
                Chọn thành viên nhận hóa đơn{' '}
                {selectedUserIds.length > 0 && (
                  <Text strong className="text-indigo-600 text-xs">
                    ({selectedUserIds.length} người được chọn)
                  </Text>
                )}
              </span>
              <Space size="middle">
                {selectedTeamId && currentTeam && (currentTeam.members?.length ?? 0) > 0 && (
                  <Button
                    type="link"
                    size="small"
                    className="p-0 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
                    onClick={() => {
                      const memberIds = (currentTeam.members ?? []).map(m => m.user_id);
                      form.setFieldsValue({ user_ids: memberIds });
                    }}
                  >
                    ⚡ Chọn cả team ({currentTeam.members?.length ?? 0})
                  </Button>
                )}
                {selectedUserIds.length > 0 && (
                  <Button
                    type="link"
                    size="small"
                    className="p-0 text-xs text-red-500 hover:text-red-700"
                    onClick={() => form.setFieldsValue({ user_ids: [] })}
                  >
                    ✕ Bỏ chọn tất cả
                  </Button>
                )}
                {users.length > 0 && selectedUserIds.length === 0 && (
                  <Button
                    type="link"
                    size="small"
                    className="p-0 text-xs text-gray-500 hover:text-gray-700"
                    onClick={() => form.setFieldsValue({ user_ids: users.map(u => u.id) })}
                  >
                    Chọn tất cả mọi người
                  </Button>
                )}
              </Space>
            </div>
          }
          rules={[{ required: true, message: 'Vui lòng chọn ít nhất 1 thành viên nhận hóa đơn' }]}
        >
          <Select
            mode="multiple"
            placeholder="Tìm kiếm và chọn các thành viên (hoặc bấm 'Chọn cả team' ở trên)"
            allowClear
            showSearch
            optionFilterProp="children"
          >
            {currentTeam && teamMembers.length > 0 && (
              <Select.OptGroup label={`Thành viên nhóm ${currentTeam.team_name} (${teamMembers.length})`}>
                {teamMembers.map(u => (
                  <Option key={u.id} value={u.id}>
                    {u.name} ({u.email})
                  </Option>
                ))}
              </Select.OptGroup>
            )}
            {otherUsers.length > 0 && (
              <Select.OptGroup label={currentTeam ? `Các thành viên khác trong công ty (${otherUsers.length})` : 'Tất cả thành viên'}>
                {otherUsers.map(u => (
                  <Option key={u.id} value={u.id}>
                    {u.name} ({u.email})
                  </Option>
                ))}
              </Select.OptGroup>
            )}
          </Select>
        </Form.Item>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 bg-gray-50 p-4 rounded-xl border border-gray-100">
          <Form.Item
            name="violation_price"
            label="Đơn giá 1 vi phạm (VNĐ)"
            rules={[{ required: true }]}
          >
            <CurrencyInput
              className="w-full"
            />
          </Form.Item>

          <Form.Item
            name="fund_amount"
            label="Tiền quỹ tháng (VNĐ)"
            rules={[{ required: true }]}
          >
            <CurrencyInput
              className="w-full"
            />
          </Form.Item>
        </div>

        <Divider titlePlacement="left">Hạng mục bổ sung (Tùy chọn)</Divider>
        <Form.List name="extra_items">
          {(fields, { add, remove }) => (
            <>
              {fields.map(({ key, name, ...restField }) => (
                <Space key={key} wrap style={{ display: 'flex', marginBottom: 16 }} align="baseline" className="bg-gray-50 p-3 rounded-lg border border-dashed border-gray-200">
                  <Form.Item
                    {...restField}
                    name={[name, 'item_type']}
                    rules={[{ required: true, message: 'Chọn loại' }]}
                    style={{ width: 140, marginBottom: 0 }}
                  >
                    <Select placeholder="Loại">
                      <Option value={InvoiceItemType.DINING}>Ăn uống</Option>
                      <Option value={InvoiceItemType.OTHER}>Khác</Option>
                    </Select>
                  </Form.Item>

                  <Form.Item
                    {...restField}
                    name={[name, 'note']}
                    rules={[{ required: true, message: 'Nhập nội dung' }]}
                    style={{ marginBottom: 0 }}
                  >
                    <Input placeholder="Nội dung" style={{ width: 250 }} />
                  </Form.Item>

                  <Form.Item
                    {...restField}
                    name={[name, 'amount']}
                    rules={[{ required: true, message: 'Nhập tiền' }]}
                    style={{ marginBottom: 0 }}
                  >
                    <CurrencyInput
                      min={0}
                      placeholder="Số tiền"
                      style={{ width: 150 }}
                    />
                  </Form.Item>

                  <Button type="text" danger icon={<DeleteOutlined />} onClick={() => remove(name)} />
                </Space>
              ))}
              <Button type="dashed" onClick={() => add()} block icon={<PlusOutlined />} className="mt-2">
                Thêm hạng mục bổ sung
              </Button>
            </>
          )}
        </Form.List>

        {previewData.length > 0 && (
          <div className="mt-6">
            <Divider titlePlacement="left">Bản xem trước ({previewData.length} người dùng)</Divider>
            <Table
              dataSource={previewData}
              columns={columns}
              rowKey="user_id"
              pagination={{ pageSize: 5 }}
              size="small"
              className="border border-gray-100 rounded-lg overflow-hidden"
            />
            <Alert
              message="Lưu ý: Chỉ những thành viên có số tiền > 0 mới được tạo hóa đơn."
              type="info"
              showIcon
              className="mt-3"
            />
          </div>
        )}
      </Form>
    </Modal>
  );
};

export default CreateMonthlyInvoiceModal;
