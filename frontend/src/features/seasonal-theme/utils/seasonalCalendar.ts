import {
  CHRISTMAS_WINDOW_END_DAY,
  CHRISTMAS_WINDOW_END_MONTH,
  CHRISTMAS_WINDOW_START_MONTH,
  VALID_CONFIG_MODES,
} from '../constants/seasonal.constants';
import type {
  CountdownDisplay,
  SeasonalConfigMode,
  VietnamCalendarDate,
} from '../types/seasonal.types';

const VIETNAM_TIMEZONE = 'Asia/Ho_Chi_Minh';

const vietnamDateFormatter = new Intl.DateTimeFormat('en-CA', {
  timeZone: VIETNAM_TIMEZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
});

/**
 * Normalizes raw VITE_SEASONAL_THEME input to a valid SeasonalConfigMode.
 * Falls back to 'auto' for missing or unrecognized values.
 */
export function parseSeasonalConfigMode(raw?: string): SeasonalConfigMode {
  if (typeof raw !== 'string') {
    return 'auto';
  }

  const normalized = raw.trim().toLowerCase();
  const matched = VALID_CONFIG_MODES.find((mode) => mode === normalized);
  return matched ?? 'auto';
}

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

/**
 * Returns true when the given Vietnam calendar date falls within 01/12 - 02/01.
 */
export function isInChristmasWindow(date: VietnamCalendarDate): boolean {
  return (
    date.month === CHRISTMAS_WINDOW_START_MONTH ||
    (date.month === CHRISTMAS_WINDOW_END_MONTH &&
      date.day <= CHRISTMAS_WINDOW_END_DAY)
  );
}

/**
 * Determines whether the Christmas theme should be active from config mode and date.
 */
export function resolveChristmasActive(
  configMode: SeasonalConfigMode,
  date: VietnamCalendarDate,
): boolean {
  if (configMode === 'christmas') {
    return true;
  }
  if (configMode === 'off') {
    return false;
  }
  return isInChristmasWindow(date);
}

/**
 * Computes the non-negative Vietnamese Christmas countdown display for a given date.
 */
export function getChristmasCountdown(date: VietnamCalendarDate): CountdownDisplay {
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

/**
 * Reads and validates VITE_SEASONAL_THEME from Vite build/runtime environment.
 */
export function readEnvSeasonalConfigMode(): SeasonalConfigMode {
  const rawEnv = import.meta.env.VITE_SEASONAL_THEME;
  return parseSeasonalConfigMode(typeof rawEnv === 'string' ? rawEnv : undefined);
}
