import { useMemo } from 'react';
import { Card, Typography } from 'antd';
import {
    TrophyOutlined,
    ClockCircleOutlined,
    UndoOutlined,
} from '@ant-design/icons';
import { motion, type Variants } from 'motion/react';
import type { BonusPointResponse } from '@/features/activity/types/activity.types';

const { Text } = Typography;

const itemVariants: Variants = {
    hidden: { opacity: 0, y: 20 },
    visible: {
        opacity: 1,
        y: 0,
        transition: { duration: 0.4, ease: 'easeOut' },
    },
};

export interface BonusPointStatsCardsProps {
    bonusPoints: BonusPointResponse[];
}

/**
 * Ba thẻ thống kê của sổ cái điểm cộng (chỉ hiển thị ở sub-view "Danh sách").
 */
export const BonusPointStatsCards = ({ bonusPoints }: BonusPointStatsCardsProps) => {
    const stats = useMemo(() => {
        let awardedPoints = 0;
        let reversedPoints = 0;
        let awardCount = 0;
        let reversalCount = 0;

        bonusPoints.forEach((item) => {
            const pts = item.points || 0;
            if (item.entry_type === 'AWARD') {
                awardedPoints += pts;
                awardCount += 1;
            } else {
                reversedPoints += pts;
                reversalCount += 1;
            }
        });

        return {
            awardedPoints,
            reversedPoints,
            netPoints: awardedPoints - reversedPoints,
            awardCount,
            reversalCount,
            totalCount: bonusPoints.length,
        };
    }, [bonusPoints]);

    return (
        <motion.div variants={itemVariants} className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
            <Card className="rounded-xl border border-emerald-100 dark:border-emerald-950/40 bg-gradient-to-br from-emerald-50/50 to-white dark:from-emerald-950/20 dark:to-gray-900 shadow-sm">
                <div className="flex items-center justify-between">
                    <div>
                        <Text type="secondary" className="text-xs uppercase tracking-wider font-semibold">Điểm cộng hiệu lực</Text>
                        <div className="text-2xl font-bold text-emerald-700 dark:text-emerald-400 mt-1">{stats.netPoints >= 0 ? `+${stats.netPoints}` : stats.netPoints}</div>
                        <Text type="secondary" className="text-xs">{stats.totalCount} lượt ghi nhận</Text>
                    </div>
                    <div className="w-10 h-10 rounded-xl bg-emerald-100 dark:bg-emerald-900/50 text-emerald-600 flex items-center justify-center text-lg">
                        <TrophyOutlined />
                    </div>
                </div>
            </Card>

            <Card className="rounded-xl border border-blue-100 dark:border-blue-950/40 bg-gradient-to-br from-blue-50/50 to-white dark:from-blue-950/20 dark:to-gray-900 shadow-sm">
                <div className="flex items-center justify-between">
                    <div>
                        <Text type="secondary" className="text-xs uppercase tracking-wider font-semibold">Đã cộng (AWARD)</Text>
                        <div className="text-2xl font-bold text-blue-700 dark:text-blue-400 mt-1">+{stats.awardedPoints}</div>
                        <Text type="secondary" className="text-xs">{stats.awardCount} lượt cộng điểm</Text>
                    </div>
                    <div className="w-10 h-10 rounded-xl bg-blue-100 dark:bg-blue-900/50 text-blue-600 flex items-center justify-center text-lg">
                        <ClockCircleOutlined />
                    </div>
                </div>
            </Card>

            <Card className="rounded-xl border border-red-100 dark:border-red-950/40 bg-gradient-to-br from-red-50/50 to-white dark:from-red-950/20 dark:to-gray-900 shadow-sm">
                <div className="flex items-center justify-between">
                    <div>
                        <Text type="secondary" className="text-xs uppercase tracking-wider font-semibold">Đã hoàn tác (REVERSAL)</Text>
                        <div className="text-2xl font-bold text-red-700 dark:text-red-400 mt-1">-{stats.reversedPoints}</div>
                        <Text type="secondary" className="text-xs">{stats.reversalCount} lượt hoàn tác</Text>
                    </div>
                    <div className="w-10 h-10 rounded-xl bg-red-100 dark:bg-red-900/50 text-red-600 flex items-center justify-center text-lg">
                        <UndoOutlined />
                    </div>
                </div>
            </Card>
        </motion.div>
    );
};

export default BonusPointStatsCards;
