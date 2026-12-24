import { useSeasonalTheme } from '../context/seasonalThemeContextState';
import type { SeasonalFabCompanionProps } from '../types/seasonal.types';

/** Renders the active theme's floating chat companion slot when available. */
export function SeasonalFabCompanion({ chatOpen }: SeasonalFabCompanionProps) {
  const { activeSlots } = useSeasonalTheme();
  const FabCompanion = activeSlots?.FabCompanion;

  if (!FabCompanion) {
    return null;
  }

  return <FabCompanion chatOpen={chatOpen} />;
}
