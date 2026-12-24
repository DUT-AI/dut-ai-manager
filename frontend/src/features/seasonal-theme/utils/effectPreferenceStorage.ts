import {
  EFFECT_MODE_STORAGE_KEY,
  LEGACY_SNOW_MODE_STORAGE_KEY,
  VALID_EFFECT_MODES,
} from '../constants/seasonal.constants';
import type { AmbientEffectMode } from '../types/seasonal.types';

/**
 * Reads the persisted ambient effect mode from localStorage safely.
 * Checks the neutral key first and falls back read-only to the legacy key.
 * Returns null if storage is unavailable or contains an invalid value.
 */
export function readStoredEffectMode(): AmbientEffectMode | null {
  if (typeof window === 'undefined') {
    return null;
  }

  try {
    const raw =
      window.localStorage.getItem(EFFECT_MODE_STORAGE_KEY) ??
      window.localStorage.getItem(LEGACY_SNOW_MODE_STORAGE_KEY);
    if (raw === null) {
      return null;
    }

    const matched = VALID_EFFECT_MODES.find((mode) => mode === raw);
    return matched ?? null;
  } catch {
    return null;
  }
}

/**
 * Persists the user's selected ambient effect mode to the neutral storage key.
 * Storage errors (e.g., private browsing restrictions) are ignored.
 */
export function writeStoredEffectMode(mode: AmbientEffectMode): void {
  if (typeof window === 'undefined') {
    return;
  }

  try {
    window.localStorage.setItem(EFFECT_MODE_STORAGE_KEY, mode);
  } catch {
    // Ignore storage access errors in restricted or private browser modes.
  }
}
