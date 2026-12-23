import React, { useState } from 'react';
import { Button, Input, Modal, Space, Typography } from 'antd';
import { CheckCircleOutlined, CloseCircleOutlined } from '@ant-design/icons';

const { Text } = Typography;

interface DutyDetailFooterProps {
  dutyId: number;
  canManage?: boolean;
  isFinalized: boolean;
  updatingTask: boolean;
  onClose: () => void;
  onInitiateApproveAll: () => void;
  onReject?: (dutyId: number, reason: string) => void;
}

export const DutyDetailFooter: React.FC<DutyDetailFooterProps> = ({
  dutyId,
  canManage,
  isFinalized,
  updatingTask,
  onClose,
  onInitiateApproveAll,
  onReject,
}) => {
  const [isRejectOpen, setIsRejectOpen] = useState(false);
  const [rejectReason, setRejectReason] = useState('');

  const handleConfirmReject = () => {
    if (onReject) {
      onReject(dutyId, rejectReason || 'Chưa đạt yêu cầu vệ sinh, vui lòng dọn dẹp lại');
      setIsRejectOpen(false);
      setRejectReason('');
      onClose();
    }
  };

  return (
    <>
      <div className="flex justify-between items-center w-full">
        <div>
          {canManage && !isFinalized && (
            <Space>
              <Button
                type="primary"
                icon={<CheckCircleOutlined />}
                className="!bg-emerald-600 hover:!bg-emerald-500 font-semibold"
                loading={updatingTask}
                onClick={onInitiateApproveAll}
              >
                Duyệt đạt tất cả
              </Button>
              <Button
                danger
                icon={<CloseCircleOutlined />}
                onClick={() => setIsRejectOpen(true)}
              >
                Từ chối cả ca
              </Button>
            </Space>
          )}
        </div>
        <Button onClick={onClose}>Đóng</Button>
      </div>

      {/* Modal từ chối cả ca */}
      <Modal
        title="Từ chối minh chứng trực nhật"
        open={isRejectOpen}
        onOk={handleConfirmReject}
        onCancel={() => {
          setIsRejectOpen(false);
          setRejectReason('');
        }}
        okText="Xác nhận từ chối"
        cancelText="Hủy"
        okButtonProps={{ danger: true }}
      >
        <div className="py-2">
          <Text type="secondary" className="block mb-2 text-xs">
            Vui lòng nhập lý do từ chối để học viên nắm được các khu vực chưa đạt (sàn, quạt, bàn, rác...) và dọn dẹp lại trước 22h00:
          </Text>
          <Input.TextArea
            rows={3}
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
            placeholder="Ví dụ: Bàn học dãy 2 chưa lau sạch, rác cuối phòng chưa đổ..."
          />
        </div>
      </Modal>
    </>
  );
};
