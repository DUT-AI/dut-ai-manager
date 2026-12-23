import {
  SNOW_MODE_STORAGE_KEY,
  VALID_SNOW_MODES,
} from '../constants/seasonal.constants';
import type { SnowfallMode } from '../types/seasonal.types';

/**
 * Reads the persisted snowfall mode from localStorage safely.
 * Returns null if storage is unavailable or contains an invalid value.
 */
export function readStoredSnowMode(): SnowfallMode | null {
  if (typeof window === 'undefined') {
    return null;
  }

  try {
    const raw = window.localStorage.getItem(SNOW_MODE_STORAGE_KEY);
    if (raw === null) {
      return null;
    }

    const matched = VALID_SNOW_MODES.find((mode) => mode === raw);
    return matched ?? null;
  } catch {
    return null;
  }
}

/**
 * Persists the user's selected snowfall mode to localStorage safely.
 * Storage errors (e.g., private browsing restrictions) are ignored.
 */
export function writeStoredSnowMode(mode: SnowfallMode): void {
  if (typeof window === 'undefined') {
    return;
  }

  try {
    window.localStorage.setItem(SNOW_MODE_STORAGE_KEY, mode);
  } catch {
    // Ignore storage access errors in restricted or private browser modes.
  }
}
