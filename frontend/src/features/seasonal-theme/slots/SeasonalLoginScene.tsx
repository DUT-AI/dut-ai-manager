import { useSeasonalTheme } from '../context/seasonalThemeContextState';

/** Renders the active theme's login background scene slot when available. */
export function SeasonalLoginScene() {
  const { activeSlots } = useSeasonalTheme();
  const LoginScene = activeSlots?.LoginScene;

  if (!LoginScene) {
    return null;
  }

  return <LoginScene />;
}
