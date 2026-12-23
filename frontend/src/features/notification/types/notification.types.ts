import type { Schema } from '@/types/api';

export type NotificationCategory = Schema<'NotificationCategory'>;
export type NotificationLevel = Schema<'NotificationLevel'>;
export type Notification = Schema<'NotificationDto'>;

export interface NotificationFilterParams {
    category?: NotificationCategory;
    is_read?: boolean;
    page?: number;
    page_size?: number;
}

export type UnreadCountResponse = Schema<'UnreadCountDto'>;
