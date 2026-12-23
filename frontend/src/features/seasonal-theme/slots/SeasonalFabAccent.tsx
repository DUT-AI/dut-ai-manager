import { useSeasonalTheme } from '../context/seasonalThemeContextState';

interface SeasonalFabAccentProps {
  hidden?: boolean;
}

/** Renders the active theme's floating action button accent when visible. */
export function SeasonalFabAccent({ hidden = false }: SeasonalFabAccentProps) {
  const { activeSlots } = useSeasonalTheme();
  const FabAccent = activeSlots?.FabAccent;

  if (hidden || !FabAccent) {
    return null;
  }

  return <FabAccent />;
}
