import type { SeasonalThemeDescriptor } from '../../types/seasonal.types';
import { isInChristmasWindow } from './calendar';
import {
  CHRISTMAS_FAVICON_HREF,
  CHRISTMAS_FAVICON_TYPE,
  CHRISTMAS_THEME_ID,
  CHRISTMAS_THEME_NAME,
  CHRISTMAS_THEME_PRIORITY,
} from './constants';

/**
 * Eagerly registered descriptor for the Christmas theme plugin.
 * Must never statically import bundle, CSS, or component modules.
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
