import { useSeasonalTheme } from '../context/seasonalThemeContextState';

/** Renders the active theme's ambient effect toggle control when supported. */
export function SeasonalEffectToggle() {
  const { activeTheme, activeSlots } = useSeasonalTheme();
  const EffectToggle = activeSlots?.EffectToggle;

  if (!activeTheme?.supportsAmbientEffect || !EffectToggle) {
    return null;
  }

  return <EffectToggle />;
}
