import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import {
  CALENDAR_REFRESH_INTERVAL_MS,
  DEFAULT_FAVICON_HREF,
  DEFAULT_FAVICON_TYPE,
  EFFECT_MODE_CYCLE,
} from '../constants/seasonal.constants';
import {
  SEASONAL_THEMES,
  resolveActiveTheme,
} from '../registry/seasonalThemes';
import type {
  AmbientEffectMode,
  SeasonalThemeBundle,
  SeasonalThemeSlots,
  SeasonalThemeState,
  VietnamCalendarDate,
} from '../types/seasonal.types';
import {
  readStoredEffectMode,
  writeStoredEffectMode,
} from '../utils/effectPreferenceStorage';
import { readEnvSeasonalConfigValue } from '../utils/seasonalConfig';
import { getVietnamCalendarDate } from '../utils/vietnamCalendar';
import { SeasonalThemeContext } from './seasonalThemeContextState';

const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)';

const themeBundleCache = new Map<string, SeasonalThemeBundle>();

function getInitialReducedMotion(): boolean {
  if (
    typeof window === 'undefined' ||
    typeof window.matchMedia !== 'function'
  ) {
    return false;
  }
  return window.matchMedia(REDUCED_MOTION_QUERY).matches;
}

function getInitialEffectMode(reducedMotion: boolean): AmbientEffectMode {
  const stored = readStoredEffectMode();
  if (stored !== null) {
    return stored;
  }
  return reducedMotion ? 'off' : 'full';
}

interface SeasonalThemeProviderProps {
  children: ReactNode;
}

interface LoadedBundleState {
  themeId: string;
  slots: SeasonalThemeSlots;
}

/**
 * Provides seasonal theme activation state, lazy bundle loading with caching,
 * Vietnam calendar tracking, reduced-motion detection, ambient effect mode
 * persistence, and dynamic favicon synchronization.
 */
export function SeasonalThemeProvider({ children }: SeasonalThemeProviderProps) {
  const configValue = useMemo(
    () => readEnvSeasonalConfigValue(SEASONAL_THEMES),
    [],
  );

  const [prefersReducedMotion, setPrefersReducedMotion] = useState<boolean>(
    getInitialReducedMotion,
  );
  const [effectMode, setEffectModeState] = useState<AmbientEffectMode>(() =>
    getInitialEffectMode(getInitialReducedMotion()),
  );
  const effectModeRef = useRef<AmbientEffectMode>(effectMode);

  useEffect(() => {
    effectModeRef.current = effectMode;
  }, [effectMode]);

  const [calendarDate, setCalendarDate] = useState<VietnamCalendarDate>(() =>
    getVietnamCalendarDate(),
  );
  const [loadedBundle, setLoadedBundle] = useState<LoadedBundleState | null>(
    null,
  );

  useEffect(() => {
    if (
      typeof window === 'undefined' ||
      typeof window.matchMedia !== 'function'
    ) {
      return undefined;
    }

    const mediaQuery = window.matchMedia(REDUCED_MOTION_QUERY);
    const handleChange = (event: MediaQueryListEvent) => {
      setPrefersReducedMotion(event.matches);
    };

    if (typeof mediaQuery.addEventListener === 'function') {
      mediaQuery.addEventListener('change', handleChange);
      return () => {
        mediaQuery.removeEventListener('change', handleChange);
      };
    }

    return undefined;
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined' || typeof document === 'undefined') {
      return undefined;
    }

    const syncCalendarDate = () => {
      const next = getVietnamCalendarDate();
      setCalendarDate((prev) => {
        if (
          prev.year === next.year &&
          prev.month === next.month &&
          prev.day === next.day
        ) {
          return prev;
        }
        return next;
      });
    };

    const handleVisibilityChange = () => {
      if (!document.hidden) {
        syncCalendarDate();
      }
    };

    const intervalId = window.setInterval(
      syncCalendarDate,
      CALENDAR_REFRESH_INTERVAL_MS,
    );
    document.addEventListener('visibilitychange', handleVisibilityChange);

    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener('visibilitychange', handleVisibilityChange);
    };
  }, []);

  const activeTheme = useMemo(
    () => resolveActiveTheme(configValue, calendarDate, SEASONAL_THEMES),
    [configValue, calendarDate],
  );

  const cachedBundle = activeTheme
    ? themeBundleCache.get(activeTheme.id)
    : undefined;

  const activeSlots = activeTheme
    ? (cachedBundle?.slots ??
      (loadedBundle?.themeId === activeTheme.id ? loadedBundle.slots : null))
    : null;

  const isThemeBundleLoaded = activeTheme !== null && activeSlots !== null;

  useEffect(() => {
    if (!activeTheme || themeBundleCache.has(activeTheme.id)) {
      return undefined;
    }

    let cancelled = false;
    activeTheme
      .loadBundle()
      .then((bundle) => {
        themeBundleCache.set(activeTheme.id, bundle);
        if (!cancelled) {
          setLoadedBundle({ themeId: activeTheme.id, slots: bundle.slots });
        }
      })
      .catch((error: unknown) => {
        console.warn(
          `Failed to load seasonal theme bundle "${activeTheme.id}":`,
          error,
        );
      });

    return () => {
      cancelled = true;
    };
  }, [activeTheme]);

  useEffect(() => {
    if (typeof document === 'undefined') {
      return;
    }

    const favicon = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
    if (!favicon) {
      return;
    }

    if (activeTheme) {
      favicon.setAttribute('href', activeTheme.favicon.href);
      favicon.setAttribute('type', activeTheme.favicon.type);
    } else {
      favicon.setAttribute('href', DEFAULT_FAVICON_HREF);
      favicon.setAttribute('type', DEFAULT_FAVICON_TYPE);
    }
  }, [activeTheme]);

  const setEffectMode = useCallback((mode: AmbientEffectMode) => {
    effectModeRef.current = mode;
    setEffectModeState(mode);
    writeStoredEffectMode(mode);
  }, []);

  const cycleEffectMode = useCallback(() => {
    const currentIndex = EFFECT_MODE_CYCLE.indexOf(effectModeRef.current);
    const nextIndex =
      currentIndex === -1 ? 0 : (currentIndex + 1) % EFFECT_MODE_CYCLE.length;
    const nextMode = EFFECT_MODE_CYCLE[nextIndex];
    effectModeRef.current = nextMode;
    setEffectModeState(nextMode);
    writeStoredEffectMode(nextMode);
  }, []);

  const value = useMemo<SeasonalThemeState>(
    () => ({
      configValue,
      activeTheme,
      activeSlots,
      isThemeBundleLoaded,
      calendarDate,
      effectMode,
      prefersReducedMotion,
      cycleEffectMode,
      setEffectMode,
    }),
    [
      configValue,
      activeTheme,
      activeSlots,
      isThemeBundleLoaded,
      calendarDate,
      effectMode,
      prefersReducedMotion,
      cycleEffectMode,
      setEffectMode,
    ],
  );

  return (
    <SeasonalThemeContext.Provider value={value}>
      {children}
    </SeasonalThemeContext.Provider>
  );
}
