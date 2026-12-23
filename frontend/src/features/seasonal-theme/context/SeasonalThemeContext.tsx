import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import {
  CHRISTMAS_FAVICON_HREF,
  DEFAULT_FAVICON_HREF,
  SNOW_MODE_CYCLE,
} from '../constants/seasonal.constants';
import type {
  SeasonalThemeState,
  SnowfallMode,
  VietnamCalendarDate,
} from '../types/seasonal.types';
import {
  getChristmasCountdown,
  getVietnamCalendarDate,
  readEnvSeasonalConfigMode,
  resolveChristmasActive,
} from '../utils/seasonalCalendar';
import {
  readStoredSnowMode,
  writeStoredSnowMode,
} from '../utils/snowPreferenceStorage';

const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)';
const CALENDAR_REFRESH_INTERVAL_MS = 60_000;

const SeasonalThemeContext = createContext<SeasonalThemeState | undefined>(
  undefined,
);

function getInitialReducedMotion(): boolean {
  if (
    typeof window === 'undefined' ||
    typeof window.matchMedia !== 'function'
  ) {
    return false;
  }
  return window.matchMedia(REDUCED_MOTION_QUERY).matches;
}

function getInitialSnowMode(reducedMotion: boolean): SnowfallMode {
  const stored = readStoredSnowMode();
  if (stored !== null) {
    return stored;
  }
  return reducedMotion ? 'off' : 'full';
}

interface SeasonalThemeProviderProps {
  children: ReactNode;
}

/**
 * Provides seasonal theme activation state, Vietnam calendar countdown,
 * reduced-motion detection, snowfall mode persistence, and dynamic favicon sync.
 */
export function SeasonalThemeProvider({ children }: SeasonalThemeProviderProps) {
  const configMode = readEnvSeasonalConfigMode();

  const [prefersReducedMotion, setPrefersReducedMotion] = useState<boolean>(
    getInitialReducedMotion,
  );
  const [snowMode, setSnowModeState] = useState<SnowfallMode>(() =>
    getInitialSnowMode(getInitialReducedMotion()),
  );
  const snowModeRef = useRef<SnowfallMode>(snowMode);

  useEffect(() => {
    snowModeRef.current = snowMode;
  }, [snowMode]);
  const [calendarDate, setCalendarDate] = useState<VietnamCalendarDate>(() =>
    getVietnamCalendarDate(),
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

  const isChristmasActive = useMemo(
    () => resolveChristmasActive(configMode, calendarDate),
    [configMode, calendarDate],
  );

  const countdown = useMemo(
    () => getChristmasCountdown(calendarDate),
    [calendarDate],
  );

  useEffect(() => {
    if (typeof document === 'undefined') {
      return;
    }

    const favicon = document.querySelector<HTMLLinkElement>('link[rel="icon"]');
    if (!favicon) {
      return;
    }

    if (isChristmasActive) {
      favicon.setAttribute('href', CHRISTMAS_FAVICON_HREF);
      favicon.setAttribute('type', 'image/svg+xml');
    } else {
      favicon.setAttribute('href', DEFAULT_FAVICON_HREF);
      favicon.setAttribute('type', 'image/jpeg');
    }
  }, [isChristmasActive]);

  const setSnowMode = useCallback((mode: SnowfallMode) => {
    snowModeRef.current = mode;
    setSnowModeState(mode);
    writeStoredSnowMode(mode);
  }, []);

  const cycleSnowMode = useCallback(() => {
    const currentIndex = SNOW_MODE_CYCLE.indexOf(snowModeRef.current);
    const nextIndex =
      currentIndex === -1 ? 0 : (currentIndex + 1) % SNOW_MODE_CYCLE.length;
    const nextMode = SNOW_MODE_CYCLE[nextIndex];
    snowModeRef.current = nextMode;
    setSnowModeState(nextMode);
    writeStoredSnowMode(nextMode);
  }, []);

  const value = useMemo<SeasonalThemeState>(
    () => ({
      configMode,
      isChristmasActive,
      snowMode,
      prefersReducedMotion,
      countdown,
      cycleSnowMode,
      setSnowMode,
    }),
    [
      configMode,
      isChristmasActive,
      snowMode,
      prefersReducedMotion,
      countdown,
      cycleSnowMode,
      setSnowMode,
    ],
  );

  return (
    <SeasonalThemeContext.Provider value={value}>
      {children}
    </SeasonalThemeContext.Provider>
  );
}

/**
 * Returns the active seasonal theme state.
 * Throws if called outside SeasonalThemeProvider.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function useSeasonalTheme(): SeasonalThemeState {
  const context = useContext(SeasonalThemeContext);
  if (context === undefined) {
    throw new Error(
      'useSeasonalTheme must be used within SeasonalThemeProvider',
    );
  }
  return context;
}
