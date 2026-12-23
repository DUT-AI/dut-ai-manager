import React, { useState, useEffect } from 'react';
import { Select, Checkbox, Tag, Alert, Spin, Space, Button, Typography, Segmented } from 'antd';
import {
  CodeOutlined,
  TrophyOutlined,
  SearchOutlined,
  CheckSquareOutlined,
  AppstoreOutlined,
} from '@ant-design/icons';
import { useQuizLessons, useQuizLessonCatalog } from '../hooks/useHomeworks';
import type { QuizLesson, QuizLessonCatalog } from '../types/homework.types';

const { Text } = Typography;

export type SelectionMode = 'ALL' | 'SELECTED';

export interface QuizLessonSelectorProps {
  selectedSlug?: string;
  selectionMode: SelectionMode;
  selectedExerciseIds: string[];
  requiresCoding: boolean;
  onSelectLesson: (lesson: QuizLesson, catalog?: QuizLessonCatalog) => void;
  onChangeSelectionMode: (mode: SelectionMode, allExerciseIds: string[]) => void;
  onChangeSelectedExercises: (exerciseIds: string[]) => void;
  disabled?: boolean;
}

export const QuizLessonSelector: React.FC<QuizLessonSelectorProps> = ({
  selectedSlug,
  selectionMode,
  selectedExerciseIds,
  requiresCoding,
  onSelectLesson,
  onChangeSelectionMode,
  onChangeSelectedExercises,
  disabled = false,
}) => {
  const [searchInput, setSearchInput] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const {
    data: lessonsData,
    isLoading: isSearching,
    isError: isSearchError,
  } = useQuizLessons(debouncedSearch, !disabled);

  const {
    data: catalog,
    isLoading: isCatalogLoading,
    isError: isCatalogError,
  } = useQuizLessonCatalog(selectedSlug, Boolean(selectedSlug));

  const lessons = lessonsData?.data ?? [];
  const exercises = catalog?.exercises ?? [];
  const allExerciseIds = exercises.map((ex) => ex.id);

  const handleLessonChange = (slug: string) => {
    const lesson = lessons.find((item) => item.slug === slug);
    if (lesson) {
      onSelectLesson(lesson);
    }
  };

  const handleModeChange = (mode: SelectionMode) => {
    onChangeSelectionMode(mode, allExerciseIds);
  };

  return (
    <div className="space-y-2.5">
      <div>
        <div className="flex items-center justify-between mb-1">
          <Text className="text-xs font-semibold text-gray-700 dark:text-gray-300 flex items-center gap-1.5">
            <SearchOutlined className="text-indigo-500" />
            Bài học từ hệ thống Quiz
          </Text>
          {catalog && (
            <Space size={4}>
              <Tag color={catalog.has_coding ? 'indigo' : 'default'} className="m-0 text-[10px] rounded-full px-2">
                <CodeOutlined /> {catalog.coding_count} bài
              </Tag>
              <Tag color={catalog.has_game ? 'purple' : 'default'} className="m-0 text-[10px] rounded-full px-2">
                <TrophyOutlined /> {catalog.game_question_count} câu
              </Tag>
            </Space>
          )}
        </div>

        <Select
          showSearch
          filterOption={false}
          value={selectedSlug || undefined}
          placeholder="Tìm theo tên bài học trên Quiz..."
          onSearch={setSearchInput}
          onChange={handleLessonChange}
          loading={isSearching}
          disabled={disabled}
          size="middle"
          notFoundContent={
            isSearching ? (
              <div className="py-2 text-center">
                <Spin size="small" />
              </div>
            ) : isSearchError ? (
              <Text type="danger" className="text-xs">
                Không thể kết nối Quiz API
              </Text>
            ) : (
              <Text type="secondary" className="text-xs">
                Không tìm thấy bài học phù hợp
              </Text>
            )
          }
          className="w-full"
          optionLabelProp="label"
          options={lessons.map((lesson) => ({
            value: lesson.slug,
            label: lesson.name,
            lesson,
          }))}
          optionRender={(option) => {
            const lesson = option.data.lesson as QuizLesson;
            return (
              <div className="flex items-center justify-between gap-2 py-0.5">
                <span className="font-medium text-xs text-gray-900 dark:text-gray-100 truncate">
                  {lesson.name}
                </span>
                <Space size={4} className="shrink-0">
                  {lesson.has_coding && (
                    <Tag color="indigo" className="m-0 text-[10px]">
                      <CodeOutlined /> {lesson.coding_count}
                    </Tag>
                  )}
                  {lesson.has_game && (
                    <Tag color="purple" className="m-0 text-[10px]">
                      <TrophyOutlined /> {lesson.game_question_count}
                    </Tag>
                  )}
                </Space>
              </div>
            );
          }}
        />
      </div>

      {/* Selection mode & optional coding exercise subset */}
      {selectedSlug && requiresCoding && (
        <div className="rounded-xl border border-indigo-100 dark:border-zinc-700 bg-indigo-50/30 dark:bg-zinc-900/60 p-3 space-y-2.5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <Text className="text-xs font-semibold text-gray-700 dark:text-gray-200 flex items-center gap-1.5">
              <CheckSquareOutlined className="text-indigo-600" />
              Phạm vi bài tập Coding
            </Text>

            <Segmented<SelectionMode>
              size="small"
              value={selectionMode}
              onChange={handleModeChange}
              disabled={disabled}
              options={[
                {
                  value: 'ALL',
                  label: (
                    <span className="inline-flex items-center gap-1 text-xs">
                      <AppstoreOutlined /> Tất cả ({exercises.length})
                    </span>
                  ),
                },
                {
                  value: 'SELECTED',
                  label: (
                    <span className="inline-flex items-center gap-1 text-xs">
                      <CheckSquareOutlined /> Chỉ định ({selectedExerciseIds.length})
                    </span>
                  ),
                },
              ]}
            />
          </div>

          {isCatalogLoading ? (
            <div className="py-2 flex items-center justify-center gap-2 text-xs text-gray-500">
              <Spin size="small" /> Đang tải bài tập con...
            </div>
          ) : isCatalogError ? (
            <Alert
              type="error"
              showIcon
              className="text-xs py-1.5"
              message="Không thể tải danh mục bài tập con từ Quiz."
            />
          ) : exercises.length === 0 ? (
            <Alert
              type="warning"
              showIcon
              className="text-xs py-1.5"
              message="Bài học này chưa có bài tập Coding nào trên Quiz."
            />
          ) : selectionMode === 'ALL' ? (
            <Text type="secondary" className="text-xs block">
              Áp dụng toàn bộ <strong>{exercises.length}</strong> bài tập con và tự động cập nhật nếu Quiz thêm bài mới.
            </Text>
          ) : (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <Text type="secondary" className="text-[11px]">
                  Đã chọn <strong className="text-indigo-600">{selectedExerciseIds.length}/{exercises.length}</strong> bài (không tự thêm khi Quiz cập nhật bài mới)
                </Text>
                <Space size={8}>
                  <Button
                    type="link"
                    size="small"
                    className="!p-0 !h-auto text-[11px]"
                    onClick={() => onChangeSelectedExercises(allExerciseIds)}
                  >
                    Chọn hết
                  </Button>
                  <Button
                    type="link"
                    size="small"
                    className="!p-0 !h-auto text-[11px] text-gray-500"
                    onClick={() => onChangeSelectedExercises([])}
                  >
                    Bỏ chọn
                  </Button>
                </Space>
              </div>

              <Checkbox.Group
                value={selectedExerciseIds}
                onChange={(vals) => onChangeSelectedExercises(vals as string[])}
                className="w-full"
              >
                <div className="grid grid-cols-1 gap-1 max-h-40 overflow-y-auto pr-1">
                  {exercises.map((ex, idx) => (
                    <label
                      key={ex.id}
                      className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-white dark:bg-zinc-800 border border-gray-100 dark:border-zinc-700 hover:border-indigo-300 cursor-pointer transition-colors"
                    >
                      <Checkbox value={ex.id} />
                      <span className="text-xs text-gray-800 dark:text-gray-200 flex-1 truncate">
                        {idx + 1}. {ex.title}
                      </span>
                    </label>
                  ))}
                </div>
              </Checkbox.Group>

              {selectedExerciseIds.length === 0 && (
                <div className='mt-2'> <Alert
                  type="error"
                  showIcon
                  className="text-xs py-1.5 mt-2"
                  message="Chọn ít nhất 1 bài tập con hoặc chuyển sang chế độ Tất cả."
                /></div>

              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
