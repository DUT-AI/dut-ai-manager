import { christmasThemeDescriptor } from '../themes/christmas/descriptor';
import type {
  SeasonalConfigValue,
  SeasonalThemeDescriptor,
  VietnamCalendarDate,
} from '../types/seasonal.types';

/**
 * Eagerly registered seasonal theme descriptors.
 * Theme plugins register here without importing their lazy bundles or CSS.
 */
export const SEASONAL_THEMES: readonly SeasonalThemeDescriptor[] = [
  christmasThemeDescriptor,
];

/**
 * Resolves the active seasonal theme descriptor from config value and date.
 * - 'off': returns null.
 * - specific theme id: returns matching theme or null if unregistered.
 * - 'auto': returns the highest-priority active theme (ties keep earlier order).
 */
export function resolveActiveTheme(
  configValue: SeasonalConfigValue,
  date: VietnamCalendarDate,
  themes: readonly SeasonalThemeDescriptor[] = SEASONAL_THEMES,
): SeasonalThemeDescriptor | null {
  if (configValue === 'off') {
    return null;
  }

  if (configValue !== 'auto') {
    return themes.find((theme) => theme.id === configValue) ?? null;
  }

  let selected: SeasonalThemeDescriptor | null = null;
  for (const theme of themes) {
    if (!theme.isActive(date)) {
      continue;
    }
    if (selected === null || theme.priority > selected.priority) {
      selected = theme;
    }
  }

  return selected;
}
