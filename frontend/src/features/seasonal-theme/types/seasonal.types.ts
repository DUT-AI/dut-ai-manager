/** System-wide seasonal theme mode configured via VITE_SEASONAL_THEME. */
export type SeasonalConfigMode = 'auto' | 'christmas' | 'off';

/** User-controlled snowfall effect intensity mode. */
export type SnowfallMode = 'full' | 'header' | 'off';

/** Christmas countdown milestone phase in Vietnam timezone (UTC+7). */
export type CountdownPhase = 'countdown' | 'christmas_eve' | 'christmas_day' | 'year_end';

/** Calendar date projected to Asia/Ho_Chi_Minh timezone. */
export interface VietnamCalendarDate {
  year: number;
  month: number;
  day: number;
}

/** Computed countdown text and phase for the winter cabin card. */
export interface CountdownDisplay {
  phase: CountdownPhase;
  label: string;
  daysRemaining: number | null;
}

/** Friendly club wish item displayed in the waving snowman speech bubble. */
export interface SnowmanWishItem {
  id: string;
  text: string;
}

/** Public seasonal theme state exposed through SeasonalThemeContext. */
export interface SeasonalThemeState {
  configMode: SeasonalConfigMode;
  isChristmasActive: boolean;
  snowMode: SnowfallMode;
  prefersReducedMotion: boolean;
  countdown: CountdownDisplay;
  cycleSnowMode: () => void;
  setSnowMode: (mode: SnowfallMode) => void;
}
