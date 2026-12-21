import { useState } from 'react';
import {
    Tabs,
    Typography,
    Space,
    Grid,
    DatePicker,
    Button,
    Popconfirm,
    notification,
} from 'antd';
import {
    BarChartOutlined,
    CalendarOutlined,
    CrownOutlined,
    LineChartOutlined,
    SyncOutlined,
} from '@ant-design/icons';
import dayjs, { type Dayjs } from 'dayjs';
import { motion, type Variants } from 'motion/react';
import { Agentation } from 'agentation';

import { useAuth } from '@/features/auth';
import { ReportPermission } from '@/features/rbac/types/rbac.types';
import { reportService } from '@/features/academic-report/services/report.service';
import ActivityParticipationPage from './ActivityParticipationPage';
import ActivityTitlesPage from './ActivityTitlesPage';
import ActivityTrendPage from './ActivityTrendPage';

const { Title, Text } = Typography;
const { useBreakpoint } = Grid;

const containerVariants: Variants = {
    hidden: { opacity: 0 },
    visible: {
        opacity: 1,
        transition: {
            staggerChildren: 0.1,
        },
    },
};

const itemVariants: Variants = {
    hidden: { opacity: 0, y: 15 },
    visible: {
        opacity: 1,
        y: 0,
        transition: { duration: 0.35, ease: 'easeOut' },
    },
};

const getErrorMessage = (error: unknown, fallback: string): string => {
    if (typeof error === 'object' && error !== null && 'response' in error) {
        const res = (error as { response?: { data?: { message?: unknown } } }).response;
        if (typeof res?.data?.message === 'string' && res.data.message) {
            return res.data.message;
        }
    }
    return fallback;
};

const ActivityReportPage = () => {
    const screens = useBreakpoint();
    const { hasPermission } = useAuth();
    const canRecalculate = hasPermission(ReportPermission.READ_ALL);

    const [activeTab, setActiveTab] = useState<'participation' | 'title' | 'trend'>('participation');
    const [selectedDate, setSelectedDate] = useState<Dayjs>(() => dayjs());
    const [recalculating, setRecalculating] = useState(false);
    const [refreshKey, setRefreshKey] = useState(0);

    const selectedMonth = selectedDate.month() + 1;
    const selectedYear = selectedDate.year();
    const monthLabel = selectedDate.format('MM/YYYY');

    const handleRecalculate = async () => {
        setRecalculating(true);
        try {
            const result = await reportService.recalculateMonthlyStats(selectedMonth, selectedYear);
            const counts = result.title_counts || {};
            notification.success({
                message: `Đã thống kê & tính lại danh hiệu tháng ${monthLabel}`,
                description: (
                    <div className="text-xs space-y-1">
                        <div>Đã cập nhật cho <strong>{result.processed_users}</strong> thành viên đang hoạt động:</div>
                        <div>
                            Tích cực: <strong>{counts['Tích cực'] ?? 0}</strong> · Bình thường: <strong>{counts['Bình thường'] ?? 0}</strong> · Hoạt động kém: <strong>{counts['Hoạt động kém'] ?? 0}</strong> · Chưa hoạt động: <strong>{counts['Chưa hoạt động'] ?? 0}</strong>
                        </div>
                    </div>
                ),
                duration: 5,
            });
            setRefreshKey((prev) => prev + 1);
        } catch (error) {
            notification.error({
                message: 'Thống kê & tính lại danh hiệu thất bại',
                description: getErrorMessage(error, 'Không thể tính lại thống kê tháng. Vui lòng thử lại.'),
            });
        } finally {
            setRecalculating(false);
        }
    };

    return (
        <>
            <motion.div
                variants={containerVariants}
                initial="hidden"
                animate="visible"
                className="w-full p-4 md:p-6"
            >
                {/* Header Page */}
                <motion.div
                    variants={itemVariants}
                    className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-4"
                >
                    <Space size="middle">
                        <div className="hidden md:flex w-12 h-12 rounded-xl bg-orange-50 items-center justify-center text-orange-600 shadow-sm">
                            <BarChartOutlined className="text-2xl" />
                        </div>
                        <div>
                            <Title level={3} className="text-xl md:text-2xl m-0 text-orange-600">
                                Báo cáo Hoạt động
                            </Title>
                            <Text type="secondary" className="text-xs md:text-sm">
                                Xem thống kê tham gia sinh hoạt, bảng xếp hạng danh hiệu và xu hướng hoạt động
                            </Text>
                        </div>
                    </Space>

                    <Space wrap className="w-full md:w-auto justify-start md:justify-end">
                        <DatePicker
                            picker="month"
                            format="MM/YYYY"
                            allowClear={false}
                            value={selectedDate}
                            onChange={(val) => {
                                if (val) setSelectedDate(val);
                            }}
                            className="w-36"
                        />
                        {canRecalculate && (
                            <Popconfirm
                                title={`Thống kê & tính lại danh hiệu tháng ${monthLabel}?`}
                                description="Hệ thống sẽ tổng hợp lại giờ sinh hoạt, điểm cộng, vi phạm và cập nhật danh hiệu cho toàn bộ thành viên."
                                okText="Tính lại"
                                cancelText="Hủy"
                                onConfirm={handleRecalculate}
                            >
                                <Button
                                    type="primary"
                                    icon={<SyncOutlined spin={recalculating} />}
                                    loading={recalculating}
                                    className="bg-orange-500 hover:bg-orange-600 border-none shadow-sm font-medium"
                                >
                                    Thống kê & Tính lại danh hiệu
                                </Button>
                            </Popconfirm>
                        )}
                    </Space>
                </motion.div>

                {/* Tabs full-width with destroyInactiveTabPane */}
                <motion.div variants={itemVariants} className="w-full">
                    <Tabs
                        activeKey={activeTab}
                        onChange={(key) => setActiveTab(key as 'participation' | 'title' | 'trend')}
                        destroyInactiveTabPane={true}
                        size="large"
                        className="custom-report-tabs w-full"
                        tabBarStyle={{
                            padding: !screens.md ? '0 8px' : '0 16px',
                            margin: '0 0 16px 0',
                            borderBottom: '1px solid #f1f5f9',
                        }}
                        items={[
                            {
                                key: 'participation',
                                label: (
                                    <Space>
                                        <CalendarOutlined />
                                        <span>Chi tiết</span>
                                    </Space>
                                ),
                                children: (
                                    <ActivityParticipationPage
                                        month={selectedMonth}
                                        year={selectedYear}
                                        refreshKey={refreshKey}
                                    />
                                ),
                            },
                            {
                                key: 'title',
                                label: (
                                    <Space>
                                        <CrownOutlined />
                                        <span>Danh hiệu</span>
                                    </Space>
                                ),
                                children: (
                                    <ActivityTitlesPage
                                        month={selectedMonth}
                                        year={selectedYear}
                                        refreshKey={refreshKey}
                                    />
                                ),
                            },
                            {
                                key: 'trend',
                                label: (
                                    <Space>
                                        <LineChartOutlined />
                                        <span>Xu hướng hoạt động</span>
                                    </Space>
                                ),
                                children: (
                                    <ActivityTrendPage
                                        month={selectedMonth}
                                        year={selectedYear}
                                        refreshKey={refreshKey}
                                    />
                                ),
                            },
                        ]}
                    />
                </motion.div>
            </motion.div>

            <style>{`
                .custom-report-tabs .ant-tabs-nav::before {
                    display: none;
                }
                .custom-report-tabs .ant-tabs-tab {
                    padding: 14px 0 !important;
                    margin-right: 32px !important;
                    transition: all 0.3s ease;
                }
                .custom-report-tabs .ant-tabs-tab-active .ant-tabs-tab-btn {
                    color: #f97316 !important;
                    font-weight: 600;
                }
                .custom-report-tabs .ant-tabs-ink-bar {
                    background: #f97316 !important;
                    height: 3px !important;
                    border-radius: 3px 3px 0 0;
                }
                .ant-table-thead > tr > th {
                    background: #fcfcfd !important;
                    color: #64748b !important;
                    font-size: 12px !important;
                    text-transform: uppercase !important;
                    letter-spacing: 0.025em !important;
                    font-weight: 700 !important;
                    border-bottom: 1px solid #f1f5f9 !important;
                }
                .ant-table-tbody > tr > td {
                    border-bottom: 1px solid #f8fafc !important;
                    padding: 16px !important;
                }
                .ant-table-tbody > tr:hover > td {
                    background: #fffaf5 !important;
                }
            `}</style>
            <Agentation />
        </>
    );
};

export default ActivityReportPage;
