import type { ReactNode } from 'react';
import { useSeasonalTheme } from '../context/seasonalThemeContextState';

interface SeasonalCardDecoratorProps {
  children: ReactNode;
}

/**
 * Wraps card content alongside an optional sibling overlay so loading the
 * seasonal bundle never unmounts or remounts children.
 */
export function SeasonalCardDecorator({
  children,
}: SeasonalCardDecoratorProps) {
  const { activeSlots } = useSeasonalTheme();
  const Overlay = activeSlots?.CardDecoratorOverlay;
  const wrapperClassName = Overlay
    ? (activeSlots?.cardDecoratorWrapperClassName ?? 'relative')
    : 'relative';

  return (
    <div className={wrapperClassName}>
      {Overlay && <Overlay />}
      <div className="relative z-10">{children}</div>
    </div>
  );
}
