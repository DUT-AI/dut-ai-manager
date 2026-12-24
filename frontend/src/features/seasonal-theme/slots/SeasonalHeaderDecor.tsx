import { useSeasonalTheme } from '../context/seasonalThemeContextState';

/** Renders the active theme's header decoration slot when available. */
export function SeasonalHeaderDecor() {
  const { activeSlots } = useSeasonalTheme();
  const HeaderDecor = activeSlots?.HeaderDecor;

  if (!HeaderDecor) {
    return null;
  }

  return <HeaderDecor />;
}
