import type { AmbientEffectMode } from '../types/seasonal.types';

/** LocalStorage key persisting the user's ambient effect preference. */
export const EFFECT_MODE_STORAGE_KEY = 'dutai_seasonal_effect_mode';

/** Legacy read-only fallback key from the earlier Christmas-only implementation. */
export const LEGACY_SNOW_MODE_STORAGE_KEY = 'dutai_christmas_snow_mode';

/** Default favicon path when no seasonal theme is active. */
export const DEFAULT_FAVICON_HREF = '/logo.jpg';

/** Default favicon MIME type when no seasonal theme is active. */
export const DEFAULT_FAVICON_TYPE = 'image/jpeg';

/** Allowed values for AmbientEffectMode stored in localStorage. */
export const VALID_EFFECT_MODES: readonly AmbientEffectMode[] = [
  'full',
  'header',
  'off',
];

/** Toggle sequence for the header ambient effect button. */
export const EFFECT_MODE_CYCLE: readonly AmbientEffectMode[] = [
  'full',
  'header',
  'off',
];

/** Interval in milliseconds for refreshing the Vietnam calendar date. */
export const CALENDAR_REFRESH_INTERVAL_MS = 60_000;
