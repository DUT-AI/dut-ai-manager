export { SeasonalThemeProvider } from './context/SeasonalThemeContext';
export { useSeasonalTheme } from './context/seasonalThemeContextState';
export {
  SeasonalBackdrop,
  SeasonalHeaderDecor,
  SeasonalBrandLogo,
  SeasonalEffectToggle,
  SeasonalSidebarCard,
  SeasonalGreetingBadge,
  SeasonalCardDecorator,
  SeasonalLoginScene,
  SeasonalLoginCardOverlay,
  SeasonalLoginBadge,
  SeasonalFabCompanion,
  SeasonalFabAccent,
} from './slots';
export {
  SEASONAL_THEMES,
  resolveActiveTheme,
} from './registry/seasonalThemes';
export { getVietnamCalendarDate } from './utils/vietnamCalendar';
export {
  parseSeasonalConfigValue,
  readEnvSeasonalConfigValue,
} from './utils/seasonalConfig';
export {
  readStoredEffectMode,
  writeStoredEffectMode,
} from './utils/effectPreferenceStorage';
export {
  EFFECT_MODE_STORAGE_KEY,
  LEGACY_SNOW_MODE_STORAGE_KEY,
  DEFAULT_FAVICON_HREF,
  DEFAULT_FAVICON_TYPE,
  VALID_EFFECT_MODES,
  EFFECT_MODE_CYCLE,
  CALENDAR_REFRESH_INTERVAL_MS,
} from './constants/seasonal.constants';
export type {
  VietnamCalendarDate,
  AmbientEffectMode,
  SeasonalConfigValue,
  SeasonalFaviconConfig,
  SeasonalBackdropProps,
  SeasonalBrandLogoProps,
  SeasonalFabCompanionProps,
  SeasonalThemeSlots,
  SeasonalThemeBundle,
  SeasonalThemeDescriptor,
  SeasonalThemeState,
} from './types/seasonal.types';
