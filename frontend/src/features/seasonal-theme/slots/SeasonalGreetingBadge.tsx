import { useSeasonalTheme } from '../context/seasonalThemeContextState';

/** Renders the active theme's greeting badge slot when available. */
export function SeasonalGreetingBadge() {
  const { activeSlots } = useSeasonalTheme();
  const GreetingBadge = activeSlots?.GreetingBadge;

  if (!GreetingBadge) {
    return null;
  }

  return <GreetingBadge />;
}
