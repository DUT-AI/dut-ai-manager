import type { ReactNode } from 'react';
import { useSeasonalTheme } from '../context/seasonalThemeContextState';

interface SeasonalSidebarCardProps {
  fallback: ReactNode;
}

/** Renders the active theme's sidebar card slot or falls back to default UI. */
export function SeasonalSidebarCard({ fallback }: SeasonalSidebarCardProps) {
  const { activeSlots } = useSeasonalTheme();
  const SidebarCard = activeSlots?.SidebarCard;

  if (!SidebarCard) {
    return <>{fallback}</>;
  }

  return <SidebarCard />;
}
