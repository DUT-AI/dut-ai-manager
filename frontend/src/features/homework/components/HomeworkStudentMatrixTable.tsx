import React, { useMemo, useState } from 'react';
import { Table, Input, Select, Tag, Avatar, Button, Space, Typography, Tooltip } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import {
  SearchOutlined,
  CheckCircleOutlined,
  ClockCircleOutlined,
  WarningOutlined,
  HistoryOutlined,
  CodeOutlined,
  TrophyOutlined,
  CalendarOutlined,
  UserOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type { StudentHomeworkDetail } from '../types/homework.types';

const { Text } = Typography;

type MatrixFilter =
  | 'all'
  | 'completed'
  | 'in_progress'
  | 'not_started'
  | 'overdue'
  | 'extended';

export interface HomeworkStudentMatrixTableProps {
  students: StudentHomeworkDetail[];
  requiresCoding: boolean;
  requiresGame: boolean;
  isLoading?: boolean;
  onSelectStudent: (student: StudentHomeworkDetail) => void;
}

export const HomeworkStudentMatrixTable: React.FC<HomeworkStudentMatrixTableProps> = ({
  students,
  requiresCoding,
  requiresGame,
  isLoading = false,
  onSelectStudent,
}) => {
  const [searchText, setSearchText] = useState('');
  const [statusFilter, setStatusFilter] = useState<MatrixFilter>('all');

  const filteredStudents = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    return students.filter((s) => {
      if (q) {
        const matchesName = (s.name ?? '').toLowerCase().includes(q);
        const matchesId = String(s.user_id).includes(q);
        if (!matchesName && !matchesId) return false;
      }

      if (statusFilter === 'completed') return s.completion_status === 'COMPLETED';
      if (statusFilter === 'in_progress') return s.completion_status === 'IN_PROGRESS';
      if (statusFilter === 'not_started') return s.completion_status === 'NOT_STARTED';
      if (statusFilter === 'overdue') return s.timeliness_status === 'OVERDUE';
      if (statusFilter === 'extended') return Boolean(s.is_deadline_extended);
      return true;
    });
  }, [students, searchText, statusFilter]);

  const renderOverallStatus = (record: StudentHomeworkDetail) => {
    const isCompleted = record.completion_status === 'COMPLETED';
    const isLate = record.timeliness_status === 'LATE';
    const isOverdue = record.timeliness_status === 'OVERDUE';
    const isInProgress = record.completion_status === 'IN_PROGRESS';

    if (isCompleted && !isLate) {
      return (
        <Tag color="success" icon={<CheckCircleOutlined />} className="m-0 rounded-md font-medium">
          Hoàn thành đúng hạn
        </Tag>
      );
    }
    if (isCompleted && isLate) {
      return (
        <Tag color="cyan" icon={<CheckCircleOutlined />} className="m-0 rounded-md font-medium">
          Hoàn thành trễ
        </Tag>
      );
    }
    if (isOverdue) {
      return (
        <Tag color="error" icon={<WarningOutlined />} className="m-0 rounded-md font-medium">
          {isInProgress ? 'Quá hạn (Làm dở)' : 'Quá hạn'}
        </Tag>
      );
    }
    if (isInProgress) {
      return (
        <Tag color="warning" icon={<ClockCircleOutlined />} className="m-0 rounded-md font-medium">
          Đang làm dở
        </Tag>
      );
    }
    return (
      <Tag color="default" icon={<ClockCircleOutlined />} className="m-0 rounded-md font-medium">
        Chưa nộp
      </Tag>
    );
  };

  const columns: ColumnsType<StudentHomeworkDetail> = [
    {
      title: 'Học viên',
      key: 'student',
      fixed: 'left',
      width: 220,
      render: (_, record) => (
        <div className="flex items-center gap-2.5">
          <Avatar
            src={record.avatar_url || undefined}
            icon={<UserOutlined />}
            size={34}
            className="bg-indigo-100 text-indigo-600 flex-shrink-0"
          />
          <div className="min-w-0">
            <div className="font-semibold text-sm text-gray-900 dark:text-gray-100 truncate">
              {record.name}
            </div>
            <div className="text-[11px] text-gray-400 font-mono">
              ID #{record.user_id}
            </div>
          </div>
        </div>
      ),
    },
    {
      title: 'Trạng thái tổng',
      key: 'overall',
      width: 170,
      render: (_, record) => renderOverallStatus(record),
    },
    ...(requiresCoding
      ? [
          {
            title: (
              <span className="flex items-center gap-1">
                <CodeOutlined className="text-indigo-500" /> Coding
              </span>
            ),
            key: 'coding',
            width: 150,
            render: (_: unknown, record: StudentHomeworkDetail) => {
              const completed = record.total_coding_completed ?? 0;
              const required = record.total_coding_required ?? 0;
              const isDone = required > 0 && completed >= required;
              return (
                <Space direction="vertical" size={2}>
                  <Tag
                    color={isDone ? 'success' : completed > 0 ? 'warning' : 'default'}
                    className="m-0 font-semibold text-xs rounded-md"
                  >
                    {completed}/{required} bài đạt
                  </Tag>
                  {record.coding_submitted_at && (
                    <span className="text-[11px] text-gray-400">
                      {dayjs(record.coding_submitted_at).format('DD/MM HH:mm')}
                    </span>
                  )}
                </Space>
              );
            },
          },
        ]
      : []),
    ...(requiresGame
      ? [
          {
            title: (
              <span className="flex items-center gap-1">
                <TrophyOutlined className="text-purple-500" /> Game
              </span>
            ),
            key: 'game',
            width: 140,
            render: (_: unknown, record: StudentHomeworkDetail) => (
              <Space direction="vertical" size={2}>
                <Tag
                  color={record.game_is_submitted ? 'success' : 'default'}
                  className="m-0 font-semibold text-xs rounded-md"
                >
                  {record.game_is_submitted ? 'Đạt' : 'Chưa đạt'}
                </Tag>
                {record.game_submitted_at && (
                  <span className="text-[11px] text-gray-400">
                    {dayjs(record.game_submitted_at).format('DD/MM HH:mm')}
                  </span>
                )}
              </Space>
            ),
          },
        ]
      : []),
    {
      title: (
        <span className="flex items-center gap-1">
          <CalendarOutlined className="text-indigo-500" /> Hạn cá nhân
        </span>
      ),
      key: 'personal_deadline',
      width: 185,
      render: (_, record) => {
        if (!record.deadline) {
          return <Text type="secondary" className="text-xs">—</Text>;
        }
        const dl = dayjs(record.deadline);
        return (
          <div className="space-y-1">
            <div className="text-xs font-medium text-gray-800 dark:text-gray-200">
              {dl.format('DD/MM/YYYY HH:mm')}
            </div>
            {record.is_deadline_extended && (
              <Tooltip title="Học viên đã được gia hạn so với hạn nộp chung">
                <Tag color="purple" className="m-0 text-[10px] font-semibold rounded-md">
                  Đã gia hạn
                </Tag>
              </Tooltip>
            )}
          </div>
        );
      },
    },
    {
      title: 'Mốc hoàn thành',
      key: 'completed_at',
      width: 150,
      render: (_, record) =>
        record.completed_at ? (
          <span className="text-xs font-medium text-emerald-700 dark:text-emerald-400">
            {dayjs(record.completed_at).format('DD/MM/YYYY HH:mm')}
          </span>
        ) : (
          <Text type="secondary" className="text-xs">—</Text>
        ),
    },
    {
      title: 'Thao tác',
      key: 'actions',
      width: 120,
      align: 'right',
      render: (_, record) => (
        <Button
          size="small"
          icon={<HistoryOutlined />}
          onClick={(e) => {
            e.stopPropagation();
            onSelectStudent(record);
          }}
          className="rounded-lg text-xs font-medium"
        >
          Lịch sử
        </Button>
      ),
    },
  ];

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
        <Input
          placeholder="Tìm theo tên hoặc ID học viên..."
          prefix={<SearchOutlined className="text-gray-400" />}
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
          allowClear
          className="sm:max-w-xs rounded-lg"
        />

        <div className="flex items-center gap-2 flex-wrap">
          <Select<MatrixFilter>
            value={statusFilter}
            onChange={setStatusFilter}
            className="w-48"
            options={[
              { value: 'all', label: `Tất cả học viên (${students.length})` },
              {
                value: 'completed',
                label: `Đã hoàn thành (${students.filter((s) => s.completion_status === 'COMPLETED').length})`,
              },
              {
                value: 'in_progress',
                label: `Đang làm dở (${students.filter((s) => s.completion_status === 'IN_PROGRESS').length})`,
              },
              {
                value: 'not_started',
                label: `Chưa nộp (${students.filter((s) => s.completion_status === 'NOT_STARTED').length})`,
              },
              {
                value: 'overdue',
                label: `Quá hạn (${students.filter((s) => s.timeliness_status === 'OVERDUE').length})`,
              },
              {
                value: 'extended',
                label: `Đã gia hạn (${students.filter((s) => s.is_deadline_extended).length})`,
              },
            ]}
          />
        </div>
      </div>

      <Table<StudentHomeworkDetail>
        rowKey="user_id"
        columns={columns}
        dataSource={filteredStudents}
        loading={isLoading}
        scroll={{ x: 920 }}
        pagination={{ pageSize: 20, showSizeChanger: true, showTotal: (t) => `Tổng ${t} học viên` }}
        onRow={(record) => ({
          onClick: () => onSelectStudent(record),
          className: 'cursor-pointer hover:bg-indigo-50/40 dark:hover:bg-zinc-700/40',
        })}
        size="middle"
      />
    </div>
  );
};
