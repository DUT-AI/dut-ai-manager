import { useState, useEffect, useMemo, useCallback } from 'react';
import {
    Modal,
    Form,
    Input,
    DatePicker,
    Select,
    Checkbox,
    message,
    Divider,
    Button,
    Space,
    Badge,
    Tag,
    Typography,
} from 'antd';
import {
    TeamOutlined,
    UserOutlined,
    CheckOutlined,
    ClearOutlined,
    CodeOutlined,
    TrophyOutlined,
    ExportOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type {
    Homework,
    HomeworkCreate,
    HomeworkDetail,
    HomeworkUpdate,
    QuizLesson,
} from '@/features/homework/types/homework.types';
import type { UserOptionDto, UserResponse } from '@/features/users/types/user.types';
import type { TeamResponse } from '@/features/teams/types/team.types';
import { homeworkService } from '@/features/homework/services/homework.service';
import { useQuizLessonCatalog } from '@/features/homework/hooks/useHomeworks';
import { useUserOptions } from '@/features/users';
import { useTeams } from '@/features/teams';
import { QuizLessonSelector, type SelectionMode } from './QuizLessonSelector';

const { Text } = Typography;

interface Props {
    open: boolean;
    editingItem: Homework | HomeworkDetail | null;
    users?: (UserOptionDto | UserResponse)[];
    teams?: TeamResponse[];
    onSuccess: () => void;
    onCancel: () => void;
}

interface HomeworkFormValues {
    title: string;
    deadline?: dayjs.Dayjs;
    link?: string;
    slug?: string;
    requires_coding?: boolean;
    requires_game?: boolean;
    team_ids?: number[];
    assignee_ids?: number[];
    force_override_deadlines?: boolean;
}

export const HomeworkFormModal = ({
    open,
    editingItem,
    users: propsUsers,
    teams: propsTeams,
    onSuccess,
    onCancel,
}: Props) => {
    const [form] = Form.useForm<HomeworkFormValues>();
    const { data: userOptions = [] } = useUserOptions();
    const { data: teamsData = [] } = useTeams();
    const users = propsUsers || userOptions;
    const teams = propsTeams || teamsData;
    const [loading, setLoading] = useState(false);
    const [selectedTeamIds, setSelectedTeamIds] = useState<number[]>([]);
    const [selectedAssigneeIds, setSelectedAssigneeIds] = useState<number[]>([]);
    const [selectedExerciseIds, setSelectedExerciseIds] = useState<string[]>([]);
    const [selectionMode, setSelectionMode] = useState<SelectionMode>('ALL');
    const [autoSelectPendingSlug, setAutoSelectPendingSlug] = useState<string | null>(null);
    const isEditing = !!editingItem;

    const watchedSlug = Form.useWatch('slug', form);
    const watchedLink = Form.useWatch('link', form);
    const watchedRequiresCoding = Form.useWatch('requires_coding', form) ?? true;
    const watchedRequiresGame = Form.useWatch('requires_game', form) ?? false;

    const { data: activeCatalog } = useQuizLessonCatalog(watchedSlug, open && Boolean(watchedSlug));

    useEffect(() => {
        if (autoSelectPendingSlug && activeCatalog && activeCatalog.slug === autoSelectPendingSlug) {
            const allIds = (activeCatalog.exercises ?? []).map((ex) => ex.id);
            setSelectedExerciseIds(allIds);
            setSelectionMode('ALL');
            setAutoSelectPendingSlug(null);
        }
    }, [autoSelectPendingSlug, activeCatalog]);

    const teamMemberMap = useMemo(() => {
        const map = new Map<number, number[]>();
        (teams || []).forEach(t => {
            const memberIds = (t.members || []).map(m => m.user_id);
            map.set(t.id, memberIds);
        });
        return map;
    }, [teams]);

    const detectMatchingTeams = useCallback((assigneeIds: number[]) => {
        const idSet = new Set(assigneeIds);
        const matched: number[] = [];
        (teams || []).forEach(t => {
            const memberIds = (t.members || []).map(m => m.user_id);
            if (memberIds.length > 0 && memberIds.every(uid => idSet.has(uid))) {
                matched.push(t.id);
            }
        });
        return matched;
    }, [teams]);

    useEffect(() => {
        if (open) {
            if (editingItem) {
                const initialAssignees = 'assignee_ids' in editingItem ? editingItem.assignee_ids ?? [] : [];
                const matchedTeams = detectMatchingTeams(initialAssignees);
                setSelectedTeamIds(matchedTeams);
                setSelectedAssigneeIds(initialAssignees);
                const existingExIds =
                    'selected_exercise_ids' in editingItem && Array.isArray(editingItem.selected_exercise_ids)
                        ? editingItem.selected_exercise_ids
                        : [];
                setSelectedExerciseIds(existingExIds);
                const mode: SelectionMode =
                    'selection_mode' in editingItem && editingItem.selection_mode === 'SELECTED'
                        ? 'SELECTED'
                        : 'ALL';
                setSelectionMode(mode);
                setAutoSelectPendingSlug(existingExIds.length === 0 && editingItem.slug ? editingItem.slug : null);

                form.setFieldsValue({
                    title: editingItem.title,
                    deadline: editingItem.deadline ? dayjs(editingItem.deadline) : undefined,
                    link: editingItem.link || '',
                    slug: editingItem.slug || '',
                    requires_coding: editingItem.requires_coding ?? false,
                    requires_game: editingItem.requires_game ?? false,
                    team_ids: matchedTeams,
                    assignee_ids: initialAssignees,
                    force_override_deadlines: false,
                });
            } else {
                setSelectedTeamIds([]);
                setSelectedAssigneeIds([]);
                setSelectedExerciseIds([]);
                setSelectionMode('ALL');
                setAutoSelectPendingSlug(null);
                form.resetFields();
                form.setFieldsValue({
                    requires_coding: true,
                    requires_game: false,
                });
            }
        }
    }, [open, editingItem, detectMatchingTeams, form]);

    const handleSelectQuizLesson = (lesson: QuizLesson) => {
        const currentTitle = form.getFieldValue('title');
        const currentLink = form.getFieldValue('link');
        const lessonUrl = 'url' in lesson && typeof lesson.url === 'string' && lesson.url.trim()
            ? lesson.url.trim()
            : '';
        const quizBaseUrl = (import.meta.env.VITE_QUIZ_URL as string | undefined)?.replace(/\/+$/, '');
        const resolvedLink = lessonUrl || (quizBaseUrl ? `${quizBaseUrl}/lessons/${lesson.slug}` : '');

        form.setFieldsValue({
            slug: lesson.slug,
            ...(!isEditing && !currentTitle ? { title: lesson.name } : {}),
            ...(resolvedLink && (!isEditing || !currentLink) ? { link: resolvedLink } : {}),
            requires_coding: lesson.has_coding,
            requires_game: lesson.has_game,
        });
        setSelectedExerciseIds([]);
        setSelectionMode('ALL');
        setAutoSelectPendingSlug(lesson.slug);
    };

    const handleChangeSelectionMode = (mode: SelectionMode, allExerciseIds: string[]) => {
        setSelectionMode(mode);
        if (mode === 'ALL') {
            setSelectedExerciseIds(allExerciseIds);
        } else if (selectedExerciseIds.length === 0 && allExerciseIds.length > 0) {
            setSelectedExerciseIds(allExerciseIds);
        }
    };

    const handleTeamChange = (newTeamIds: number[]) => {
        const currentAssignees = form.getFieldValue('assignee_ids') || [];
        const currentAssigneeSet = new Set<number>(currentAssignees);

        const newlyAdded = newTeamIds.filter(id => !selectedTeamIds.includes(id));
        newlyAdded.forEach(tId => {
            const memberIds = teamMemberMap.get(tId) || [];
            memberIds.forEach(uid => currentAssigneeSet.add(uid));
        });

        const newlyRemoved = selectedTeamIds.filter(id => !newTeamIds.includes(id));
        newlyRemoved.forEach(tId => {
            const memberIds = teamMemberMap.get(tId) || [];
            memberIds.forEach(uid => {
                const belongsToOtherSelectedTeam = newTeamIds.some(otherTId => {
                    const otherMembers = teamMemberMap.get(otherTId) || [];
                    return otherMembers.includes(uid);
                });
                if (!belongsToOtherSelectedTeam) {
                    currentAssigneeSet.delete(uid);
                }
            });
        });

        const finalAssignees = Array.from(currentAssigneeSet);
        setSelectedTeamIds(newTeamIds);
        setSelectedAssigneeIds(finalAssignees);

        form.setFieldsValue({
            team_ids: newTeamIds,
            assignee_ids: finalAssignees,
        });
    };

    const handleAssigneeChange = (newAssignees: number[]) => {
        setSelectedAssigneeIds(newAssignees);
        const matchedTeams = detectMatchingTeams(newAssignees);
        setSelectedTeamIds(matchedTeams);
        form.setFieldsValue({
            team_ids: matchedTeams,
            assignee_ids: newAssignees,
        });
    };

    const handleSelectAll = () => {
        const allUserIds = users.map(u => u.id).filter((id): id is number => id !== undefined);
        const allTeamIds = (teams || []).map(t => t.id);
        setSelectedTeamIds(allTeamIds);
        setSelectedAssigneeIds(allUserIds);
        form.setFieldsValue({
            team_ids: allTeamIds,
            assignee_ids: allUserIds,
        });
    };

    const handleClearAll = () => {
        setSelectedTeamIds([]);
        setSelectedAssigneeIds([]);
        form.setFieldsValue({
            team_ids: [],
            assignee_ids: [],
        });
    };

    const handleFinish = async (values: HomeworkFormValues) => {
        if (!values.requires_coding && !values.requires_game) {
            message.error('Vui lòng chọn ít nhất một yêu cầu: Coding hoặc Game!');
            return;
        }
        if (
            values.requires_coding &&
            values.slug?.trim() &&
            selectionMode === 'SELECTED' &&
            selectedExerciseIds.length === 0
        ) {
            message.error('Vui lòng chọn ít nhất 1 bài tập con Coding hoặc chuyển sang chế độ Tất cả!');
            return;
        }

        setLoading(true);
        try {
            const basePayload = {
                title: values.title.trim(),
                deadline: values.deadline ? values.deadline.toISOString() : '',
                link: values.link?.trim() || '',
                slug: values.slug?.trim() || null,
                requires_coding: !!values.requires_coding,
                requires_game: !!values.requires_game,
                selection_mode: values.requires_coding ? selectionMode : 'ALL',
                selected_exercise_ids:
                    values.requires_coding && selectionMode === 'SELECTED' ? selectedExerciseIds : [],
                assignee_ids: values.assignee_ids || [],
            };

            if (isEditing && editingItem) {
                const updatePayload: HomeworkUpdate = {
                    ...basePayload,
                    deadline: values.deadline ? values.deadline.toISOString() : null,
                    force_override_deadlines: !!values.force_override_deadlines,
                };
                await homeworkService.update(editingItem.id, updatePayload);
                message.success('Cập nhật bài tập thành công');
            } else {
                const createPayload: HomeworkCreate = basePayload;
                await homeworkService.create(createPayload);
                message.success('Tạo bài tập thành công');
            }
            onSuccess();
        } catch (error: unknown) {
            const err = error as { response?: { data?: { detail?: string; message?: string } }; message?: string };
            message.error(err?.response?.data?.detail || err?.response?.data?.message || err?.message || 'Thao tác thất bại');
        } finally {
            setLoading(false);
        }
    };

    return (
        <Modal
            title={
                <span className="font-semibold text-base text-gray-900 dark:text-gray-100">
                    {isEditing ? 'Chỉnh sửa bài tập' : 'Giao bài tập mới'}
                </span>
            }
            open={open}
            onCancel={onCancel}
            onOk={form.submit}
            okText={isEditing ? 'Lưu thay đổi' : 'Giao bài'}
            cancelText="Hủy"
            confirmLoading={loading}
            destroyOnHidden
            width={640}
            styles={{ body: { maxHeight: '76vh', overflowY: 'auto', paddingRight: 8 } }}
        >
            <Form form={form} layout="vertical" onFinish={handleFinish} className="mt-2 space-y-1">
                {/* Hidden slug & link fields populated automatically from QuizLessonSelector */}
                <Form.Item name="slug" hidden>
                    <Input />
                </Form.Item>
                <Form.Item name="link" hidden>
                    <Input />
                </Form.Item>

                {/* 1. Quiz lesson picker & selection_mode */}
                <div className="mb-3">
                    <QuizLessonSelector
                        selectedSlug={watchedSlug}
                        selectionMode={selectionMode}
                        selectedExerciseIds={selectedExerciseIds}
                        requiresCoding={watchedRequiresCoding}
                        onSelectLesson={handleSelectQuizLesson}
                        onChangeSelectionMode={handleChangeSelectionMode}
                        onChangeSelectedExercises={setSelectedExerciseIds}
                    />
                </div>

                {/* 2. Requirements toggle pills */}
                <div className="grid grid-cols-2 gap-2.5 mb-3">
                    <label
                        className={`flex items-center justify-between px-3 py-2 rounded-xl border cursor-pointer transition-all ${
                            watchedRequiresCoding
                                ? 'border-indigo-300 bg-indigo-50/70 dark:bg-indigo-950/40'
                                : 'border-gray-200 bg-white dark:bg-zinc-900'
                        }`}
                    >
                        <span className="flex items-center gap-2 text-xs font-semibold text-gray-800 dark:text-gray-100">
                            <CodeOutlined className={watchedRequiresCoding ? 'text-indigo-600' : 'text-gray-400'} />
                            <span>
                                Coding
                                <span className="block text-[10px] font-normal text-gray-500">
                                    Chấm xong &amp; điểm &ge; 7
                                </span>
                            </span>
                        </span>
                        <Form.Item name="requires_coding" valuePropName="checked" noStyle>
                            <Checkbox />
                        </Form.Item>
                    </label>

                    <label
                        className={`flex items-center justify-between px-3 py-2 rounded-xl border cursor-pointer transition-all ${
                            watchedRequiresGame
                                ? 'border-purple-300 bg-purple-50/70 dark:bg-purple-950/40'
                                : 'border-gray-200 bg-white dark:bg-zinc-900'
                        }`}
                    >
                        <span className="flex items-center gap-2 text-xs font-semibold text-gray-800 dark:text-gray-100">
                            <TrophyOutlined className={watchedRequiresGame ? 'text-purple-600' : 'text-gray-400'} />
                            <span>
                                Game Quiz
                                <span className="block text-[10px] font-normal text-gray-500">
                                    Hết câu &amp; không thua
                                </span>
                            </span>
                        </span>
                        <Form.Item name="requires_game" valuePropName="checked" noStyle>
                            <Checkbox />
                        </Form.Item>
                    </label>
                </div>

                {/* 3. Basic info */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <Form.Item
                        name="title"
                        label={<span className="text-xs font-semibold">Tiêu đề bài tập</span>}
                        rules={[{ required: true, message: 'Vui lòng nhập tiêu đề bài tập' }]}
                        className="!mb-2"
                    >
                        <Input placeholder="Ví dụ: Tuần 1: Python Basics" />
                    </Form.Item>

                    <Form.Item
                        name="deadline"
                        label={<span className="text-xs font-semibold">Hạn nộp chung</span>}
                        rules={[{ required: true, message: 'Vui lòng chọn hạn nộp chung' }]}
                        className="!mb-2"
                    >
                        <DatePicker
                            showTime
                            className="w-full"
                            format="DD/MM/YYYY HH:mm"
                            placeholder="Chọn ngày và giờ..."
                        />
                    </Form.Item>
                </div>

                {watchedLink && (
                    <div className="flex items-center justify-end mb-2">
                        <a
                            href={watchedLink}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-[11px] font-medium text-indigo-600 hover:text-indigo-700"
                        >
                            <ExportOutlined /> Mở xem bài trên Quiz
                        </a>
                    </div>
                )}

                {isEditing && (
                    <div className="bg-amber-50/70 px-3 py-2 rounded-xl border border-amber-200/80 mb-3">
                        <Form.Item name="force_override_deadlines" valuePropName="checked" noStyle>
                            <Checkbox className="text-xs font-medium text-amber-950">
                                Ghi đè cả hạn nộp cá nhân đã gia hạn khi đổi hạn nộp chung
                            </Checkbox>
                        </Form.Item>
                    </div>
                )}

                {/* 4. Assignees */}
                <Divider className="!my-3">
                    <div className="flex items-center gap-2">
                        <span className="text-xs font-semibold text-gray-600 uppercase tracking-wider">
                            Phân công giao bài
                        </span>
                        <Badge
                            count={selectedAssigneeIds.length}
                            overflowCount={999}
                            style={{ backgroundColor: selectedAssigneeIds.length > 0 ? '#4f46e5' : '#9ca3af' }}
                        />
                    </div>
                </Divider>

                <div className="bg-slate-50/80 dark:bg-zinc-900/60 p-3 rounded-xl border border-slate-200/80 dark:border-zinc-700 space-y-2.5">
                    <div>
                        <div className="flex items-center justify-between mb-1">
                            <Text className="text-[11px] font-semibold text-gray-500 uppercase tracking-wider">
                                Chọn nhanh theo Team
                            </Text>
                            <Space size={8}>
                                <Button
                                    type="link"
                                    size="small"
                                    icon={<CheckOutlined />}
                                    onClick={handleSelectAll}
                                    className="!p-0 !h-auto !text-[11px] !text-indigo-600 font-medium"
                                >
                                    Tất cả ({users.length})
                                </Button>
                                <Button
                                    type="link"
                                    size="small"
                                    danger
                                    icon={<ClearOutlined />}
                                    onClick={handleClearAll}
                                    className="!p-0 !h-auto !text-[11px] font-medium"
                                >
                                    Xóa hết
                                </Button>
                            </Space>
                        </div>

                        <Form.Item name="team_ids" className="!mb-0">
                            <Select
                                mode="multiple"
                                placeholder="Chọn Team để thêm nhanh thành viên..."
                                allowClear
                                value={selectedTeamIds}
                                onChange={handleTeamChange}
                                filterOption={(input: string, option?: { label?: string; value?: number }) =>
                                    (option?.label ?? '').toLowerCase().includes(input.toLowerCase())
                                }
                                options={(teams || []).map(t => ({
                                    label: `${t.team_name} (${t.member_count})`,
                                    value: t.id,
                                }))}
                                tagRender={({ label, closable, onClose }) => (
                                    <Tag
                                        color="indigo"
                                        closable={closable}
                                        onClose={onClose}
                                        className="flex items-center gap-1 font-medium my-0.5 text-[11px]"
                                    >
                                        <TeamOutlined /> {label}
                                    </Tag>
                                )}
                            />
                        </Form.Item>
                    </div>

                    <Form.Item
                        name="assignee_ids"
                        className="!mb-0"
                        label={
                            <span className="flex items-center gap-1.5 text-xs font-semibold">
                                <UserOutlined /> Thành viên được giao ({selectedAssigneeIds.length})
                            </span>
                        }
                        rules={[
                            {
                                validator: (_, value) => {
                                    if (!value || value.length === 0) {
                                        return Promise.reject(new Error('Vui lòng chọn ít nhất 1 thành viên hoặc 1 team'));
                                    }
                                    return Promise.resolve();
                                },
                            },
                        ]}
                    >
                        <Select
                            mode="multiple"
                            placeholder="Tìm và chọn thành viên cụ thể..."
                            allowClear
                            value={selectedAssigneeIds}
                            onChange={handleAssigneeChange}
                            filterOption={(input: string, option?: { label?: string; value?: number }) =>
                                (option?.label ?? '').toLowerCase().includes(input.toLowerCase())
                            }
                            options={users.map(u => ({
                                label: `${u.name} (${u.email})`,
                                value: u.id,
                            }))}
                            maxTagCount="responsive"
                        />
                    </Form.Item>
                </div>
            </Form>
        </Modal>
    );
};
