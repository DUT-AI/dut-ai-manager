import type {
  SeasonalConfigValue,
  SeasonalThemeDescriptor,
} from '../types/seasonal.types';

/**
 * Normalizes raw VITE_SEASONAL_THEME input against registered themes.
 * Returns 'off' when disabled, a matching theme id when forced, or 'auto'
 * for missing, empty, or unrecognized values.
 */
export function parseSeasonalConfigValue(
  raw: string | undefined,
  themes: readonly SeasonalThemeDescriptor[],
): SeasonalConfigValue {
  if (typeof raw !== 'string') {
    return 'auto';
  }

  const normalized = raw.trim().toLowerCase();
  if (!normalized) {
    return 'auto';
  }

  if (normalized === 'off') {
    return 'off';
  }

  const matched = themes.find((theme) => theme.id === normalized);
  return matched ? matched.id : 'auto';
}

/**
 * Reads and validates VITE_SEASONAL_THEME from Vite build/runtime environment.
 */
export function readEnvSeasonalConfigValue(
  themes: readonly SeasonalThemeDescriptor[],
): SeasonalConfigValue {
  const rawEnv = import.meta.env.VITE_SEASONAL_THEME;
  return parseSeasonalConfigValue(
    typeof rawEnv === 'string' ? rawEnv : undefined,
    themes,
  );
}
