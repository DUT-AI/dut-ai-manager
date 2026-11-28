import { CheckCircleOutlined, RightOutlined } from '@ant-design/icons';
import { Skeleton } from 'antd';
import type { ReactNode } from 'react';
import { Link } from 'react-router-dom';

export type AttentionTone = 'danger' | 'warning' | 'info';

export interface AttentionItem {
    key: string;
    icon: ReactNode;
    title: string;
    description: string;
    tone: AttentionTone;
    to: string;
}

interface AttentionSectionProps {
    items: AttentionItem[];
    isLoading: boolean;
}

const toneClasses: Record<AttentionTone, { card: string; icon: string; text: string }> = {
    danger: { card: 'bg-red-50 hover:bg-red-100', icon: 'text-red-600', text: 'text-red-900' },
    warning: { card: 'bg-orange-50 hover:bg-orange-100', icon: 'text-orange-600', text: 'text-orange-900' },
    info: { card: 'bg-blue-50 hover:bg-blue-100', icon: 'text-blue-700', text: 'text-blue-900' },
};

export const AttentionSection = ({ items, isLoading }: AttentionSectionProps) => (
    <section aria-labelledby="attention-heading" className="flex flex-col gap-3.5 rounded-2xl border border-gray-200 bg-white p-5">
        <h2 id="attention-heading" className="m-0 text-[15px] font-semibold text-gray-900">
            Cần chú ý
        </h2>

        {isLoading ? (
            <Skeleton active paragraph={{ rows: 1 }} title={false} />
        ) : items.length === 0 ? (
            <div className="flex items-center gap-3 rounded-xl bg-green-50 px-4 py-3.5 text-green-800">
                <span className="text-xl text-green-600"><CheckCircleOutlined /></span>
                <span className="text-sm font-medium">Không có mục nào cần chú ý trong tháng này.</span>
            </div>
        ) : (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
                {items.map((item) => {
                    const tone = toneClasses[item.tone];
                    return (
                        // antd's unlayered `a` reset overrides Tailwind backgrounds on <a>, so the tint lives on an inner div.
                        <Link key={item.key} to={item.to} className="block rounded-xl">
                            <div className={`flex items-center gap-3.5 rounded-xl px-4 py-3.5 transition-colors ${tone.card}`}>
                                <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-white text-xl ${tone.icon}`}>
                                    {item.icon}
                                </span>
                                <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                                    <span className="text-[15px] font-semibold text-gray-900">{item.title}</span>
                                    <span className={`truncate text-[13px] ${tone.text}`} title={item.description}>
                                        {item.description}
                                    </span>
                                </span>
                                <span className={tone.text}><RightOutlined /></span>
                            </div>
                        </Link>
                    );
                })}
            </div>
        )}
    </section>
);
