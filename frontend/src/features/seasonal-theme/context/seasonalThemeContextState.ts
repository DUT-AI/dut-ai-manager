import { createContext, useContext } from 'react';
import type { SeasonalThemeState } from '../types/seasonal.types';

export const SeasonalThemeContext = createContext<
  SeasonalThemeState | undefined
>(undefined);

/**
 * Returns the active seasonal theme state.
 * Throws if called outside SeasonalThemeProvider.
 */
export function useSeasonalTheme(): SeasonalThemeState {
  const context = useContext(SeasonalThemeContext);
  if (context === undefined) {
    throw new Error(
      'useSeasonalTheme must be used within SeasonalThemeProvider',
    );
  }
  return context;
}
