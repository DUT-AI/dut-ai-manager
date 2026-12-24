import type { ReactNode } from 'react';
import { useSeasonalTheme } from '../context/seasonalThemeContextState';

interface SeasonalBrandLogoSlotProps {
  variant: 'header' | 'login';
  fallback: ReactNode;
}

/** Renders the active theme's brand logo slot or falls back to default logo. */
export function SeasonalBrandLogo({
  variant,
  fallback,
}: SeasonalBrandLogoSlotProps) {
  const { activeSlots } = useSeasonalTheme();
  const BrandLogo = activeSlots?.BrandLogo;

  if (!BrandLogo) {
    return <>{fallback}</>;
  }

  return <BrandLogo variant={variant} />;
}
