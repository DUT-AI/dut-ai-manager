import React from 'react';
import { Descriptions, Tag, Typography } from 'antd';
import dayjs from 'dayjs';
import type { DutyResponse } from '../types/duty.types';
import { formatDutyTimeRange, formatSubmittedAt } from '../utils/dutyDisplay';

const { Text } = Typography;

interface DutyInfoSectionProps {
  duty: DutyResponse;
}

export const DutyInfoSection: React.FC<DutyInfoSectionProps> = ({ duty }) => (
  <>
    <Descriptions bordered column={2} size="small" className="text-xs">
      <Descriptions.Item label="Ngày trực" span={1}>
        <Text strong>{dayjs(duty.duty_date).format('DD/MM/YYYY')}</Text>
      </Descriptions.Item>
      <Descriptions.Item label="Khung giờ" span={1}>
        <Text strong className="text-slate-700">
          {formatDutyTimeRange(duty.start_time, duty.end_time)}
        </Text>
      </Descriptions.Item>
      <Descriptions.Item label="Nhóm trực" span={2}>
        {duty.team_names && duty.team_names.length > 1 ? (
          <div className="flex flex-wrap gap-1">
            {duty.team_names.map((tName, idx) => (
              <Tag key={idx} color={idx === 0 ? 'blue' : 'cyan'} className="text-[11px] m-0">
                👥 {tName}
              </Tag>
            ))}
          </div>
        ) : (
          <Text strong className="text-blue-600">
            {duty.team_name || `Nhóm ID: ${(duty.team_ids ?? []).join(', ')}`}
          </Text>
        )}
      </Descriptions.Item>
      {duty.meeting_title && (
        <Descriptions.Item label="Buổi sinh hoạt" span={2}>
          {duty.meeting_title}
        </Descriptions.Item>
      )}
      <Descriptions.Item label="Người nộp đại diện" span={1}>
        {duty.submitted_by_name || 'Chưa có'}
      </Descriptions.Item>
      <Descriptions.Item label="Thời điểm nộp" span={1}>
        {formatSubmittedAt(duty.submitted_at)}
      </Descriptions.Item>
    </Descriptions>

    {/* Lý do từ chối nếu có */}
    {duty.rejection_reason && (
      <div className="text-rose-700 bg-rose-50 border border-rose-200 p-2.5 rounded-lg text-xs">
        <Text strong className="text-rose-800">⚠️ Lý do từ chối:</Text>
        <div className="mt-1">{duty.rejection_reason}</div>
      </div>
    )}

    {/* Ghi chú của học viên */}
    {duty.note && (
      <div className="bg-gray-50 border border-gray-200 p-2.5 rounded-lg text-xs">
        <span className="font-semibold text-gray-700 block mb-0.5">📝 Ghi chú từ người nộp:</span>
        <span className="text-gray-600 italic whitespace-pre-line">{duty.note}</span>
      </div>
    )}
  </>
);
