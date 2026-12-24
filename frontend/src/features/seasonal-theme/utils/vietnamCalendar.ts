import type { VietnamCalendarDate } from '../types/seasonal.types';

const VIETNAM_TIMEZONE = 'Asia/Ho_Chi_Minh';

const vietnamDateFormatter = new Intl.DateTimeFormat('en-CA', {
  timeZone: VIETNAM_TIMEZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
});

/**
 * Projects a Date instance onto the Asia/Ho_Chi_Minh (UTC+7) calendar date.
 */
export function getVietnamCalendarDate(now: Date = new Date()): VietnamCalendarDate {
  const parts = vietnamDateFormatter.formatToParts(now);
  const yearPart = parts.find((part) => part.type === 'year')?.value;
  const monthPart = parts.find((part) => part.type === 'month')?.value;
  const dayPart = parts.find((part) => part.type === 'day')?.value;

  return {
    year: Number(yearPart),
    month: Number(monthPart),
    day: Number(dayPart),
  };
}
