import { useSeasonalTheme } from '../context/seasonalThemeContextState';

/** Renders the active theme's login badge slot when available. */
export function SeasonalLoginBadge() {
  const { activeSlots } = useSeasonalTheme();
  const LoginBadge = activeSlots?.LoginBadge;

  if (!LoginBadge) {
    return null;
  }

  return <LoginBadge />;
}
