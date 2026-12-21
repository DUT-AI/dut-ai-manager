import { useEffect, useState, useMemo, useCallback, useReducer } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Button, Typography, Tooltip, Spin, message } from 'antd';
import {
    LeftOutlined,
    RightOutlined,
    PlusOutlined,
    CalendarOutlined,
    ClockCircleOutlined,
    SafetyCertificateOutlined,
} from '@ant-design/icons';
import dayjs from 'dayjs';
import type { Dayjs } from 'dayjs';
import isoWeek from 'dayjs/plugin/isoWeek';
import { useMeetingsByDateRange, useCreateMeeting, useUpdateMeeting, useMeetingOverallEvaluation } from '@/features/meeting/hooks/useMeetings';
import { MeetingModal } from '@/features/meeting/components/MeetingModal';
import { MeetingOverallEvaluationModal } from '@/features/meeting/components/MeetingOverallEvaluationModal';
import { MeetingQuickEvalButton } from '@/features/meeting/components/MeetingQuickEvalButton';
import { motion, type Variants } from 'motion/react';
import type { MeetingCreate, MeetingResponse } from '@/features/meeting/types/meeting.types';
import { useCapacity } from '@/context/capacityContextState';

dayjs.extend(isoWeek);

const { Title, Text } = Typography;

const containerVariants: Variants = {
    hidden: { opacity: 0 },
    visible: {
        opacity: 1,
        transition: {
            staggerChildren: 0.05
        }
    }
};

const itemVariants: Variants = {
    hidden: { opacity: 0, y: 10 },
    visible: {
        opacity: 1,
        y: 0,
        transition: { duration: 0.3, ease: "easeOut" }
    }
};

// Timeline configuration
const DEFAULT_HOUR_START = 8;
const DEFAULT_HOUR_END = 20;
const HOUR_HEIGHT = 60; // pixels per hour

const DAY_LABELS = ['Thứ 2', 'Thứ 3', 'Thứ 4', 'Thứ 5', 'Thứ 6', 'Thứ 7', 'CN'];

// Color palette for meetings
const MEETING_COLORS = [
    { bg: 'rgba(99, 102, 241, 0.15)', border: '#6366f1', text: '#4338ca' },
    { bg: 'rgba(16, 185, 129, 0.15)', border: '#10b981', text: '#059669' },
    { bg: 'rgba(245, 158, 11, 0.15)', border: '#f59e0b', text: '#d97706' },
    { bg: 'rgba(239, 68, 68, 0.15)', border: '#ef4444', text: '#dc2626' },
    { bg: 'rgba(139, 92, 246, 0.15)', border: '#8b5cf6', text: '#7c3aed' },
    { bg: 'rgba(236, 72, 153, 0.15)', border: '#ec4899', text: '#db2777' },
    { bg: 'rgba(14, 165, 233, 0.15)', border: '#0ea5e9', text: '#0284c7' },
    { bg: 'rgba(168, 85, 247, 0.15)', border: '#a855f7', text: '#9333ea' },
];

interface PositionedMeeting {
    meeting: MeetingResponse;
    top: number;
    height: number;
    left: number; // percentage
    width: number; // percentage
    color: (typeof MEETING_COLORS)[number];
}

// --- Modal state management via useReducer ---
type MeetingModalState = {
    modalOpen: boolean;
    editingMeeting: MeetingResponse | null;
};

type MeetingModalAction =
    | { type: 'OPEN_MODAL'; payload?: { meeting?: MeetingResponse } }
    | { type: 'CLOSE_MODAL' };

const meetingModalInitialState: MeetingModalState = {
    modalOpen: false,
    editingMeeting: null,
};

function meetingModalReducer(state: MeetingModalState, action: MeetingModalAction): MeetingModalState {
    switch (action.type) {
        case 'OPEN_MODAL':
            return { ...state, modalOpen: true, editingMeeting: action.payload?.meeting ?? null };
        case 'CLOSE_MODAL':
            return { ...state, modalOpen: false, editingMeeting: null };
        default:
            return state;
    }
}

const parseDateParam = (value: string | null): Dayjs | null => {
    if (!value) return null;
    const parsed = dayjs(value, 'YYYY-MM-DD');
    return parsed.isValid() ? parsed : null;
};

const MeetingCalendarPage = () => {
    const navigate = useNavigate();
    const [searchParams, setSearchParams] = useSearchParams();

    const urlStart = parseDateParam(searchParams.get('start_date'));
    const urlEnd = parseDateParam(searchParams.get('end_date'));
    const hasValidUrlRange = Boolean(urlStart && urlEnd && !urlStart.isAfter(urlEnd, 'day'));
    const rangeStart = hasValidUrlRange ? urlStart! : dayjs().startOf('isoWeek');
    const rangeEnd = hasValidUrlRange ? urlEnd! : rangeStart.add(6, 'day');
    const viewMode: 'week' | 'month' = rangeEnd.diff(rangeStart, 'day') >= 27 ? 'month' : 'week';

    const [modalInitialDate, setModalInitialDate] = useState<Dayjs>(() => dayjs());
    const [modalState, dispatch] = useReducer(meetingModalReducer, meetingModalInitialState);
    const { modalOpen, editingMeeting } = modalState;

    // Quick evaluate (from calendar blocks)
    const [evalMeeting, setEvalMeeting] = useState<MeetingResponse | null>(null);
    const { data: evalExisting } = useMeetingOverallEvaluation(evalMeeting?.id ?? 0, Boolean(evalMeeting));

    // Capacity overload check
    const { capacityStatus } = useCapacity();
    const isOverload = capacityStatus === 'overload';

    const startDateStr = rangeStart.format('YYYY-MM-DD');
    const endDateStr = rangeEnd.format('YYYY-MM-DD');

    const { data: meetings = [], isLoading } = useMeetingsByDateRange(startDateStr, endDateStr);

    const createMutation = useCreateMeeting();
    const updateMutation = useUpdateMeeting();

    // Ensure URL always carries the selected range.
    useEffect(() => {
        if (!hasValidUrlRange) {
            setSearchParams({
                start_date: startDateStr,
                end_date: endDateStr,
            }, { replace: true });
        }
    }, [hasValidUrlRange, startDateStr, endDateStr, setSearchParams]);

    const updateRange = (start: Dayjs, end: Dayjs) => {
        setSearchParams({
            start_date: start.format('YYYY-MM-DD'),
            end_date: end.format('YYYY-MM-DD'),
        }, { replace: true });
    };

    const goToPrev = () => {
        if (viewMode === 'month') {
            const start = rangeStart.subtract(1, 'month').startOf('month');
            updateRange(start, start.endOf('month'));
        } else {
            const start = rangeStart.subtract(1, 'week').startOf('isoWeek');
            updateRange(start, start.add(6, 'day'));
        }
    };

    const goToNext = () => {
        if (viewMode === 'month') {
            const start = rangeStart.add(1, 'month').startOf('month');
            updateRange(start, start.endOf('month'));
        } else {
            const start = rangeStart.add(1, 'week').startOf('isoWeek');
            updateRange(start, start.add(6, 'day'));
        }
    };

    const goToToday = () => {
        if (viewMode === 'month') {
            const start = dayjs().startOf('month');
            updateRange(start, start.endOf('month'));
        } else {
            const start = dayjs().startOf('isoWeek');
            updateRange(start, start.add(6, 'day'));
        }
    };

    const switchViewMode = (mode: 'week' | 'month') => {
        if (mode === 'week') {
            const start = rangeStart.startOf('isoWeek');
            updateRange(start, start.add(6, 'day'));
        } else {
            const start = rangeStart.startOf('month');
            updateRange(start, start.endOf('month'));
        }
    };

    // Calendar days for the selected range
    const calendarDays = useMemo(() => {
        const dayCount = Math.max(1, rangeEnd.diff(rangeStart, 'day') + 1);
        return Array.from({ length: dayCount }, (_, i) => rangeStart.add(i, 'day'));
    }, [rangeStart, rangeEnd]);

    // Group meetings by calendar date
    const meetingsByDate = useMemo(() => {
        const grouped: Record<string, MeetingResponse[]> = {};
        meetings.forEach(m => {
            const key = dayjs(m.start_time).format('YYYY-MM-DD');
            if (!grouped[key]) grouped[key] = [];
            grouped[key].push(m);
        });
        return grouped;
    }, [meetings]);

    // Trim leading/trailing empty hours so timeline focuses on hours with meetings
    const { hourStart, hourEnd, totalHours } = useMemo(() => {
        if (meetings.length === 0) {
            return {
                hourStart: DEFAULT_HOUR_START,
                hourEnd: DEFAULT_HOUR_END,
                totalHours: DEFAULT_HOUR_END - DEFAULT_HOUR_START,
            };
        }

        let minStart = 24;
        let maxEnd = 0;

        meetings.forEach((m) => {
            const start = dayjs(m.start_time);
            const end = dayjs(m.end_time);
            const startH = start.hour() + start.minute() / 60;
            const endH = end.hour() + end.minute() / 60 + (end.second() > 0 ? end.second() / 3600 : 0);
            if (startH < minStart) minStart = startH;
            if (endH > maxEnd) maxEnd = endH;
        });

        const computedStart = Math.max(0, Math.floor(minStart));
        const computedEnd = Math.min(24, Math.max(computedStart + 1, Math.ceil(maxEnd)));

        return {
            hourStart: computedStart,
            hourEnd: computedEnd,
            totalHours: computedEnd - computedStart,
        };
    }, [meetings]);

    // Calculate positioned meetings for a given day - handle overlaps
    const getPositionedMeetings = useCallback(
        (dayMeetings: MeetingResponse[]): PositionedMeeting[] => {
            if (dayMeetings.length === 0) return [];

            // Sort by start time
            const sorted = [...dayMeetings].sort(
                (a, b) => dayjs(a.start_time).valueOf() - dayjs(b.start_time).valueOf()
            );

            // Find overlapping groups
            const groups: MeetingResponse[][] = [];
            let currentGroup: MeetingResponse[] = [sorted[0]];
            let groupEnd = dayjs(sorted[0].end_time);

            for (let i = 1; i < sorted.length; i++) {
                const meetingStart = dayjs(sorted[i].start_time);
                if (meetingStart.isBefore(groupEnd)) {
                    // Overlapping
                    currentGroup.push(sorted[i]);
                    const thisEnd = dayjs(sorted[i].end_time);
                    if (thisEnd.isAfter(groupEnd)) groupEnd = thisEnd;
                } else {
                    groups.push(currentGroup);
                    currentGroup = [sorted[i]];
                    groupEnd = dayjs(sorted[i].end_time);
                }
            }
            groups.push(currentGroup);

            // Position each meeting
            const positioned: PositionedMeeting[] = [];
            let colorIdx = 0;

            groups.forEach(group => {
                const count = group.length;
                group.forEach((meeting, index) => {
                    const startH = dayjs(meeting.start_time).hour() + dayjs(meeting.start_time).minute() / 60;
                    const endH = dayjs(meeting.end_time).hour() + dayjs(meeting.end_time).minute() / 60;
                    const clampedStart = Math.max(startH, hourStart);
                    const clampedEnd = Math.min(endH, hourEnd);
                    const top = (clampedStart - hourStart) * HOUR_HEIGHT;
                    const height = Math.max((clampedEnd - clampedStart) * HOUR_HEIGHT, 28);

                    positioned.push({
                        meeting,
                        top,
                        height,
                        left: (index / count) * 100,
                        width: 100 / count,
                        color: MEETING_COLORS[colorIdx % MEETING_COLORS.length],
                    });
                    colorIdx++;
                });
            });

            return positioned;
        },
        [hourStart, hourEnd]
    );

    // Handle meeting click -> Navigate to full Detail Page
    const handleMeetingClick = (meeting: MeetingResponse) => {
        navigate(`/dashboard/meetings/${meeting.id}`);
    };

    // Handle create
    const handleCreate = (dayDate: Dayjs) => {
        setModalInitialDate(dayDate);
        dispatch({ type: 'OPEN_MODAL' });
    };

    // Handle submit (create or edit)
    const handleSubmit = (values: MeetingCreate) => {
        if (editingMeeting) {
            updateMutation.mutate(
                { id: editingMeeting.id, data: values },
                {
                    onSuccess: () => {
                        message.success('Đã cập nhật buổi sinh hoạt');
                        dispatch({ type: 'CLOSE_MODAL' });
                    },
                    onError: (err: unknown) => {
                        const errObj = err as { response?: { data?: { message?: string; detail?: string } }; message?: string };
                        const msg =
                            errObj?.response?.data?.message ||
                            errObj?.response?.data?.detail ||
                            errObj?.message ||
                            'Không thể cập nhật buổi sinh hoạt';
                        message.error(msg);
                    },
                }
            );
        } else {
            createMutation.mutate(values, {
                onSuccess: () => {
                    message.success('Đã tạo buổi sinh hoạt thành công');
                    dispatch({ type: 'CLOSE_MODAL' });
                },
                onError: (err: unknown) => {
                    const errObj = err as { response?: { data?: { message?: string; detail?: string } }; message?: string };
                    const msg =
                        errObj?.response?.data?.message ||
                        errObj?.response?.data?.detail ||
                        errObj?.message ||
                        'Không thể tạo buổi sinh hoạt';
                    message.error(msg);
                },
            });
        }
    };

    // Check if a day is today
    const isToday = (day: Dayjs) => day.isSame(dayjs(), 'day');

    // Current time indicator position
    const now = dayjs();
    const nowHour = now.hour() + now.minute() / 60;
    const showNowLine = nowHour >= hourStart && nowHour <= hourEnd;
    const nowLineTop = (nowHour - hourStart) * HOUR_HEIGHT;

    const isCurrentRange = viewMode === 'month'
        ? rangeStart.isSame(dayjs().startOf('month'), 'month')
        : rangeStart.isSame(dayjs().startOf('isoWeek'), 'day');

    return (
        <motion.div
            variants={containerVariants}
            initial="hidden"
            animate="visible"
            className="min-w-full bg-white"
            style={{ minWidth: 1460 }}
        >
            {/* Header */}
            <motion.div variants={itemVariants} className="px-6 py-4 border-b border-gray-100 bg-white sticky top-0 z-20">
                <div className="flex items-center justify-between flex-wrap gap-3">
                    <div className="flex items-center gap-3">
                        <CalendarOutlined className="text-2xl text-indigo-500" />
                        <div>
                            <Title level={4} className="!mb-0 !text-gray-800">
                                Lịch Meeting
                            </Title>
                            <Text type="secondary" className="text-xs">
                                {viewMode === 'month'
                                    ? `Tháng ${rangeStart.format('MM/YYYY')}`
                                    : `Tuần ${rangeStart.isoWeek()}`} •{' '}
                                {rangeStart.format('DD/MM')} – {rangeEnd.format('DD/MM/YYYY')}
                            </Text>
                        </div>
                    </div>

                    <div className="flex items-center gap-2 flex-wrap">
                        <Button.Group>
                            <Button
                                type={viewMode === 'week' ? 'primary' : 'default'}
                                onClick={() => switchViewMode('week')}
                            >
                                Tuần
                            </Button>
                            <Button
                                type={viewMode === 'month' ? 'primary' : 'default'}
                                onClick={() => switchViewMode('month')}
                            >
                                Tháng
                            </Button>
                        </Button.Group>
                        <Button.Group>
                            <Button icon={<LeftOutlined />} onClick={goToPrev} />
                            <Button onClick={goToToday} type={isCurrentRange ? 'primary' : 'default'}>
                                Hôm nay
                            </Button>
                            <Button icon={<RightOutlined />} onClick={goToNext} />
                        </Button.Group>
                        <Button
                            type="primary"
                            icon={<PlusOutlined />}
                            onClick={() => handleCreate(dayjs())}
                        >
                            Tạo mới
                        </Button>
                    </div>
                </div>
            </motion.div>

            {/* Calendar grid */}
            {isLoading ? (
                <div className="flex-1 flex items-center justify-center p-20">
                    <Spin size="large" />
                </div>
            ) : (
                <motion.div variants={itemVariants}>
                    <div className="flex overflow-x-auto" style={{ minWidth: 1460 }}>
                        {/* Time gutter */}
                        <div className="w-16 flex-shrink-0 border-r border-gray-100 bg-gray-50/50">
                            {/* Day header spacer */}
                            <div className="h-16 border-b border-gray-100" />
                            {/* Hour labels */}
                            <div className="relative" style={{ height: totalHours * HOUR_HEIGHT }}>
                                {Array.from({ length: totalHours + 1 }, (_, i) => (
                                    <div
                                        key={hourStart + i}
                                        className="absolute w-full text-right pr-2 text-[11px] text-gray-400 font-medium"
                                        style={{ top: i * HOUR_HEIGHT - 7 }}
                                    >
                                        {`${hourStart + i}:00`}
                                    </div>
                                ))}
                            </div>
                        </div>

                        {/* Day columns */}
                        {calendarDays.map((day) => {
                            const dayKey = day.format('YYYY-MM-DD');
                            const dayMeetings = meetingsByDate[dayKey] || [];
                            const positioned = getPositionedMeetings(dayMeetings);
                            const today = isToday(day);

                            return (
                                <div
                                    key={dayKey}
                                    className={`flex-1 border-r border-gray-100 last:border-r-0 ${today ? 'bg-indigo-50/30' : ''
                                        }`}
                                    style={{ minWidth: viewMode === 'month' ? 160 : 200 }}
                                >
                                    {/* Day header */}
                                    <div
                                        role="button"
                                        tabIndex={0}
                                        className={`h-16 flex flex-col items-center justify-center border-b border-gray-100 transition-colors cursor-pointer hover:bg-gray-50 ${today ? 'bg-indigo-50' : ''
                                            }`}
                                        onClick={() => handleCreate(day)}
                                        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') handleCreate(day); }}
                                    >
                                        <Text
                                            className={`text-xs font-semibold uppercase tracking-wide ${today ? '!text-indigo-600' : '!text-gray-500'
                                                }`}
                                        >
                                            {DAY_LABELS[day.isoWeekday() - 1]}
                                        </Text>
                                        <div
                                            className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold mt-0.5 ${today
                                                ? 'bg-indigo-600 text-white'
                                                : 'text-gray-700'
                                                }`}
                                        >
                                            {day.date()}
                                        </div>
                                    </div>

                                    {/* Timeline grid */}
                                    <div
                                        className="relative"
                                        style={{ height: totalHours * HOUR_HEIGHT }}
                                    >
                                        {/* Hour grid lines */}
                                        {Array.from({ length: totalHours }, (_, i) => (
                                            <div
                                                key={hourStart + i}
                                                className="absolute w-full border-b border-gray-100"
                                                style={{ top: i * HOUR_HEIGHT, height: HOUR_HEIGHT }}
                                            />
                                        ))}

                                        {/* Current time line */}
                                        {today && showNowLine && (
                                            <div
                                                className="absolute w-full z-10 pointer-events-none"
                                                style={{ top: nowLineTop }}
                                            >
                                                <div className="flex items-center">
                                                    <div className="w-2.5 h-2.5 rounded-full bg-red-500 -ml-1" />
                                                    <div className="flex-1 h-0.5 bg-red-500" />
                                                </div>
                                            </div>
                                        )}

                                        {/* Meeting blocks */}
                                        {positioned.length === 0 && !isOverload && (
                                            <div className="absolute inset-0 flex items-center justify-center opacity-0 hover:opacity-100 transition-opacity">
                                                <Button
                                                    type="dashed"
                                                    icon={<PlusOutlined />}
                                                    size="small"
                                                    className="!text-gray-400"
                                                    onClick={() => handleCreate(day)}
                                                >
                                                    Thêm
                                                </Button>
                                            </div>
                                        )}

                                        {positioned.map((pm) => {
                                            const isCompact = pm.height < 50;

                                            return (
                                                <Tooltip
                                                    key={pm.meeting.id}
                                                    title={
                                                        <div>
                                                            <div className="font-semibold">{pm.meeting.title}</div>
                                                            <div className="text-xs opacity-80">
                                                                {dayjs(pm.meeting.start_time).format('HH:mm')} –{' '}
                                                                {dayjs(pm.meeting.end_time).format('HH:mm')}
                                                            </div>
                                                        </div>
                                                    }
                                                    placement="right"
                                                >
                                                    <motion.div
                                                        initial={{ scale: 0.95, opacity: 0 }}
                                                        animate={{ scale: 1, opacity: 1 }}
                                                        role="button"
                                                        tabIndex={0}
                                                        className="absolute rounded-lg cursor-pointer transition-all hover:shadow-md hover:scale-[1.02] overflow-hidden"
                                                        style={{
                                                            top: pm.top + 1,
                                                            height: pm.height - 2,
                                                            left: `calc(${pm.left}% + 2px)`,
                                                            width: `calc(${pm.width}% - 4px)`,
                                                            backgroundColor: pm.color.bg,
                                                            borderLeft: `3px solid ${pm.color.border}`,
                                                        }}
                                                        onClick={() => handleMeetingClick(pm.meeting)}
                                                        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') handleMeetingClick(pm.meeting); }}
                                                    >
                                                        <div
                                                            className={`px-2 ${isCompact ? 'py-0.5' : 'py-1.5'} h-full flex flex-col justify-between`}
                                                        >
                                                            <div>
                                                                <Text
                                                                    className={`block font-semibold leading-tight ${isCompact ? 'text-[10px]' : 'text-xs'
                                                                        }`}
                                                                    style={{ color: pm.color.text }}
                                                                    ellipsis
                                                                >
                                                                    {pm.meeting.title}
                                                                </Text>
                                                                {!isCompact && (
                                                                    <Text
                                                                        className="text-[10px] opacity-70 block"
                                                                        style={{ color: pm.color.text }}
                                                                    >
                                                                        <ClockCircleOutlined className="mr-1" />
                                                                        {dayjs(pm.meeting.start_time).format('HH:mm')} –{' '}
                                                                        {dayjs(pm.meeting.end_time).format('HH:mm')}
                                                                    </Text>
                                                                )}
                                                            </div>
                                                            {!isCompact && pm.meeting.require_check_in && (
                                                                <div className="flex items-center justify-end mt-1">
                                                                    <SafetyCertificateOutlined
                                                                        className="text-[10px]"
                                                                        style={{ color: pm.color.border }}
                                                                    />
                                                                </div>
                                                            )}
                                                        </div>
                                                        <MeetingQuickEvalButton
                                                            meeting={pm.meeting}
                                                            compact={isCompact}
                                                            onEvaluate={(m) => setEvalMeeting(m)}
                                                        />
                                                    </motion.div>
                                                </Tooltip>
                                            );
                                        })}
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </motion.div>
            )}



            {/* Meeting Modal (Create/Edit) */}
            <MeetingModal
                key={editingMeeting?.id ?? 'create'}
                open={modalOpen}
                editingItem={editingMeeting}
                initialDate={modalInitialDate}
                confirmLoading={createMutation.isPending || updateMutation.isPending}
                onSubmit={handleSubmit}
                onCancel={() => dispatch({ type: 'CLOSE_MODAL' })}
            />

            {/* Quick Evaluate Modal */}
            <MeetingOverallEvaluationModal
                key={evalMeeting?.id ?? 'none'}
                open={Boolean(evalMeeting)}
                meetingId={evalMeeting?.id ?? 0}
                meetingTitle={evalMeeting?.title}
                existingEvaluation={evalExisting ?? null}
                onSuccess={() => setEvalMeeting(null)}
                onClose={() => setEvalMeeting(null)}
                onCancel={() => setEvalMeeting(null)}
            />
        </motion.div>
    );
};

export default MeetingCalendarPage;
