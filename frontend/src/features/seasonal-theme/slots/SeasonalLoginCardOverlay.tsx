import { useSeasonalTheme } from '../context/seasonalThemeContextState';

/** Renders the active theme's login card overlay slot when available. */
export function SeasonalLoginCardOverlay() {
  const { activeSlots } = useSeasonalTheme();
  const LoginCardOverlay = activeSlots?.LoginCardOverlay;

  if (!LoginCardOverlay) {
    return null;
  }

  return <LoginCardOverlay />;
}
