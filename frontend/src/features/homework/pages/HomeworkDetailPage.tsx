import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  Typography,
  Tag,
  Button,
  Space,
  Spin,
  Empty,
  Card,
  message,
  Breadcrumb,
} from 'antd';
import {
  ArrowLeftOutlined,
  SyncOutlined,
  ExportOutlined,
  ClockCircleOutlined,
  CalendarOutlined,
  WarningOutlined,
  FileDoneOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import relativeTime from 'dayjs/plugin/relativeTime';
import 'dayjs/locale/vi';

import {
  useHomework,
  useHomeworkSubmissionStatus,
  useSyncHomeworkFromQuiz,
} from '../hooks/useHomeworks';
import { useHomeworkSubmissionMetrics } from '../hooks/useHomeworkSubmissionMetrics';
import type { StudentHomeworkDetail } from '../types/homework.types';
import { HomeworkOverviewStats } from '../components/HomeworkOverviewStats';
import { ExerciseCompletionStats } from '../components/ExerciseCompletionStats';
import { HomeworkStudentMatrixTable } from '../components/HomeworkStudentMatrixTable';
import { SubmissionHistoryModal } from '../components/SubmissionHistoryModal';

dayjs.extend(relativeTime);
dayjs.locale('vi');

const { Title, Text } = Typography;

export const HomeworkDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const homeworkId = id ? Number(id) : null;

  const { data: homework, isLoading: isHwLoading } = useHomework(homeworkId);
  const {
    data: statusData,
    isLoading: isStatusLoading,
    refetch,
  } = useHomeworkSubmissionStatus(homeworkId);
  const syncMutation = useSyncHomeworkFromQuiz();

  const [historyStudent, setHistoryStudent] = useState<StudentHomeworkDetail | null>(null);

  const isLoading = isHwLoading || isStatusLoading;
  const commonDeadline = statusData?.homework_deadline ?? homework?.deadline ?? null;
  const isOverdue = commonDeadline ? dayjs().isAfter(dayjs(commonDeadline)) : false;

  const handleSync = async () => {
    if (!homeworkId) return;
    try {
      const res = await syncMutation.mutateAsync(homeworkId);
      message.success(res?.message || 'Đồng bộ từ Quiz thành công!');
      refetch();
    } catch (error: unknown) {
      const err = error as { response?: { data?: { message?: string } } };
      message.error(err?.response?.data?.message || 'Đồng bộ từ Quiz thất bại');
    }
  };

  const {
    hasCoding,
    hasGame,
    gameSubmittedCount,
    totalSubmitted,
    totalAssigned,
    submissionPercent,
  } = useHomeworkSubmissionMetrics(homework, statusData);

  if (isLoading && !homework) {
    return (
      <div className="p-8 flex flex-col justify-center items-center gap-3 min-h-[60vh]">
        <Spin size="large" />
        <Text type="secondary" className="text-sm">Đang tải thông tin chi tiết bài tập...</Text>
      </div>
    );
  }

  if (!homework) {
    return (
      <div className="p-8">
        <Empty description="Không tìm thấy bài tập yêu cầu">
          <Button type="primary" onClick={() => navigate('/dashboard/homeworks')}>
            Quay lại danh sách bài tập
          </Button>
        </Empty>
      </div>
    );
  }

  const deadlineObj = commonDeadline ? dayjs(commonDeadline) : null;
  const students = statusData?.students ?? [];

  return (
    <div className="p-4 sm:p-6 lg:p-8 w-full space-y-6">
      {/* Top Breadcrumb & Navigation */}
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <Breadcrumb
          items={[
            {
              title: (
                <span
                  onClick={() => navigate('/dashboard/homeworks')}
                  className="cursor-pointer text-gray-500 hover:text-indigo-600 transition-colors"
                >
                  Quản lý Bài tập
                </span>
              ),
            },
            {
              title: (
                <span className="font-semibold text-gray-800 dark:text-gray-200 truncate max-w-[280px]">
                  {homework.title}
                </span>
              ),
            },
          ]}
        />

        <Button
          icon={<ArrowLeftOutlined />}
          onClick={() => navigate('/dashboard/homeworks')}
          className="rounded-lg font-medium"
        >
          Quay lại
        </Button>
      </div>

      {/* Main Header Card */}
      <div className="p-5 sm:p-6 rounded-2xl bg-white dark:bg-zinc-800 border border-gray-100 dark:border-zinc-700 shadow-xs">
        <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 pb-4 border-b border-gray-100 dark:border-zinc-700/80">
          <div className="space-y-1.5 flex-1 min-w-0">
            <div className="flex items-center gap-2.5 flex-wrap">
              <div className="w-9 h-9 rounded-xl bg-indigo-50 dark:bg-indigo-950/70 text-indigo-600 dark:text-indigo-400 flex items-center justify-center text-lg">
                <FileDoneOutlined />
              </div>
              <Title level={4} className="!mb-0 !text-xl font-bold text-gray-900 dark:text-gray-100 truncate">
                {homework.title}
              </Title>
              {isOverdue ? (
                <Tag color="error" icon={<WarningOutlined />} className="text-xs rounded-md font-semibold">
                  Đã qua hạn chung
                </Tag>
              ) : (
                <Tag color="success" icon={<ClockCircleOutlined />} className="text-xs rounded-md font-semibold">
                  Đang mở
                </Tag>
              )}
            </div>

            <div className="flex items-center gap-4 text-xs text-gray-500 dark:text-gray-400 flex-wrap pt-1">
              {deadlineObj && (
                <span className="flex items-center gap-1.5">
                  <CalendarOutlined className="text-indigo-500" />
                  <b>Hạn nộp chung:</b> {deadlineObj.format('DD/MM/YYYY HH:mm')} ({deadlineObj.fromNow()})
                </span>
              )}
              {homework.slug && (
                <span className="font-mono text-gray-400">
                  Slug: {homework.slug}
                </span>
              )}
            </div>
          </div>

          <Space size="middle" wrap>
            <Button
              icon={<SyncOutlined spin={syncMutation.isPending} className="text-indigo-600" />}
              loading={syncMutation.isPending}
              onClick={handleSync}
              className="rounded-xl font-semibold hover:border-indigo-400 h-9"
            >
              Đồng bộ từ Quiz
            </Button>

            {homework.link && (
              <Button
                type="primary"
                href={homework.link}
                target="_blank"
                rel="noopener noreferrer"
                icon={<ExportOutlined />}
                className="bg-indigo-600 hover:bg-indigo-700 rounded-xl font-semibold h-9"
              >
                Mở link Quiz
              </Button>
            )}
          </Space>
        </div>

        {/* Overview Stats */}
        <div className="pt-4 space-y-4">
          <HomeworkOverviewStats
            totalSubmitted={totalSubmitted}
            totalAssigned={totalAssigned}
            submissionPercent={submissionPercent}
          />

          {/* Sub-exercise Completion Rates */}
          <ExerciseCompletionStats
            exercises={statusData?.coding_exercises}
            hasGame={hasGame}
            gameSubmittedCount={gameSubmittedCount}
            totalAssigned={totalAssigned}
          />
        </div>
      </div>

      {/* Unified Student Matrix Section */}
      <Card
        title={
          <div className="flex items-center justify-between flex-wrap gap-2">
            <span className="font-bold text-base text-gray-900 dark:text-gray-100">
              Ma trận theo dõi học viên ({students.length})
            </span>
            <Text type="secondary" className="text-xs font-normal">
              Nhấn vào dòng học viên để xem lịch sử nộp bài theo hạn cá nhân
            </Text>
          </div>
        }
        className="rounded-2xl border border-gray-100 dark:border-zinc-700 shadow-xs bg-white dark:bg-zinc-800"
      >
        <HomeworkStudentMatrixTable
          students={students}
          requiresCoding={hasCoding}
          requiresGame={hasGame}
          isLoading={isStatusLoading}
          onSelectStudent={setHistoryStudent}
        />
      </Card>

      {/* Submission History Modal for Individual Student (evaluated against personal deadline) */}
      <SubmissionHistoryModal
        homeworkId={homeworkId}
        user={historyStudent}
        personalDeadline={historyStudent?.deadline ?? commonDeadline}
        isDeadlineExtended={Boolean(historyStudent?.is_deadline_extended)}
        commonDeadline={commonDeadline}
        open={!!historyStudent}
        onClose={() => setHistoryStudent(null)}
        allExercises={statusData?.coding_exercises}
      />
    </div>
  );
};
export default HomeworkDetailPage;
