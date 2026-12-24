import type { VietnamCalendarDate } from '../../types/seasonal.types';
import type { CountdownDisplay } from './constants';

/**
 * Computes the non-negative Vietnamese Christmas countdown display for a given date.
 */
export function getChristmasCountdown(
  date: VietnamCalendarDate,
): CountdownDisplay {
  if (date.month === 12 && date.day < 24) {
    const daysRemaining = 25 - date.day;
    return {
      phase: 'countdown',
      label: `Còn ${daysRemaining} ngày tới Noel`,
      daysRemaining,
    };
  }

  if (date.month === 12 && date.day === 24) {
    return {
      phase: 'christmas_eve',
      label: 'Đêm Giáng sinh an lành',
      daysRemaining: 1,
    };
  }

  if (date.month === 12 && date.day === 25) {
    return {
      phase: 'christmas_day',
      label: 'Chúc mừng Giáng sinh!',
      daysRemaining: 0,
    };
  }

  if (
    (date.month === 12 && date.day >= 26) ||
    (date.month === 1 && date.day <= 2)
  ) {
    return {
      phase: 'year_end',
      label: 'Chúc mừng năm mới!',
      daysRemaining: null,
    };
  }

  return {
    phase: 'countdown',
    label: 'Mùa lễ an lành!',
    daysRemaining: null,
  };
}
