import { useSeasonalTheme } from '../context/seasonalThemeContextState';

interface SeasonalBackdropProps {
  disabled?: boolean;
}

/** Renders the active theme's full ambient backdrop when enabled. */
export function SeasonalBackdrop({ disabled = false }: SeasonalBackdropProps) {
  const { activeTheme, activeSlots, effectMode } = useSeasonalTheme();
  const Backdrop = activeSlots?.Backdrop;

  if (
    !activeTheme?.supportsAmbientEffect ||
    effectMode !== 'full' ||
    disabled ||
    !Backdrop
  ) {
    return null;
  }

  return <Backdrop variant="full" />;
}
