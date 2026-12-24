import type { SeasonalBrandLogoProps } from '../../../types/seasonal.types';
import { ChristmasRobotLogo } from './ChristmasRobotLogo';

/**
 * Framed Christmas robot mascot logo for header and login page variants.
 */
export function ChristmasBrandLogo({ variant }: SeasonalBrandLogoProps) {
  if (variant === 'header') {
    return (
      <div className="hidden md:flex w-10 h-10 p-0.5 bg-white rounded-xl shadow-lg border border-white/25 items-center justify-center overflow-hidden shrink-0">
        <ChristmasRobotLogo />
      </div>
    );
  }

  return (
    <div className="w-24 h-24 rounded-full bg-white p-1.5 shadow-lg flex items-center justify-center overflow-hidden">
      <ChristmasRobotLogo />
    </div>
  );
}
