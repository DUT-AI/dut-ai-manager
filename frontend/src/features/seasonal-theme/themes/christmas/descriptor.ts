import type {
  SeasonalThemeDescriptor,
  VietnamCalendarDate,
} from '../../types/seasonal.types';

const CHRISTMAS_THEME_ID = 'christmas';
const CHRISTMAS_THEME_NAME = 'Giáng sinh';
const CHRISTMAS_THEME_PRIORITY = 100;
const CHRISTMAS_FAVICON_HREF = '/logo-christmas.svg';
const CHRISTMAS_FAVICON_TYPE = 'image/svg+xml';
const CHRISTMAS_WINDOW_START_MONTH = 12;
const CHRISTMAS_WINDOW_END_MONTH = 1;
const CHRISTMAS_WINDOW_END_DAY = 2;

function isInChristmasWindow(date: VietnamCalendarDate): boolean {
  return (
    date.month === CHRISTMAS_WINDOW_START_MONTH ||
    (date.month === CHRISTMAS_WINDOW_END_MONTH &&
      date.day <= CHRISTMAS_WINDOW_END_DAY)
  );
}

/**
 * Eagerly registered descriptor for the Christmas theme plugin.
 * Must never statically import bundle, calendar, constants, CSS, or component modules.
 */
export const christmasThemeDescriptor: SeasonalThemeDescriptor = {
  id: CHRISTMAS_THEME_ID,
  name: CHRISTMAS_THEME_NAME,
  priority: CHRISTMAS_THEME_PRIORITY,
  favicon: {
    href: CHRISTMAS_FAVICON_HREF,
    type: CHRISTMAS_FAVICON_TYPE,
  },
  supportsAmbientEffect: true,
  isActive: isInChristmasWindow,
  loadBundle: () => import('./bundle').then((mod) => mod.default),
};
