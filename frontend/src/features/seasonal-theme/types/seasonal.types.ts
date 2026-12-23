import type { ComponentType } from 'react';

/** Calendar date projected to Asia/Ho_Chi_Minh timezone. */
export interface VietnamCalendarDate {
  year: number;
  month: number;
  day: number;
}

/** User-controlled ambient effect intensity mode (e.g. snowfall, petals). */
export type AmbientEffectMode = 'full' | 'header' | 'off';

/** Normalized value of VITE_SEASONAL_THEME environment configuration. */
export type SeasonalConfigValue = 'auto' | 'off' | (string & {});

/** Dynamic favicon descriptor applied while a seasonal theme is active. */
export interface SeasonalFaviconConfig {
  href: string;
  type: string;
}

/** Props passed to a theme's ambient backdrop slot component. */
export interface SeasonalBackdropProps {
  variant: 'full' | 'header';
}

/** Props passed to a theme's brand logo slot component. */
export interface SeasonalBrandLogoProps {
  variant: 'header' | 'login';
}

/** Props passed to a theme's floating chat companion slot component. */
export interface SeasonalFabCompanionProps {
  chatOpen: boolean;
}

/** Optional UI slot components provided by a lazy-loaded seasonal theme bundle. */
export interface SeasonalThemeSlots {
  Backdrop?: ComponentType<SeasonalBackdropProps>;
  HeaderDecor?: ComponentType;
  BrandLogo?: ComponentType<SeasonalBrandLogoProps>;
  EffectToggle?: ComponentType;
  SidebarCard?: ComponentType;
  GreetingBadge?: ComponentType;
  CardDecoratorOverlay?: ComponentType;
  cardDecoratorWrapperClassName?: string;
  LoginScene?: ComponentType;
  LoginCardOverlay?: ComponentType;
  LoginBadge?: ComponentType;
  FabCompanion?: ComponentType<SeasonalFabCompanionProps>;
  FabAccent?: ComponentType;
}

/** Lazy-loaded seasonal theme bundle containing its slot implementations. */
export interface SeasonalThemeBundle {
  slots: SeasonalThemeSlots;
}

/** Lightweight eagerly registered metadata describing a seasonal theme plugin. */
export interface SeasonalThemeDescriptor {
  id: string;
  name: string;
  priority: number;
  favicon: SeasonalFaviconConfig;
  supportsAmbientEffect: boolean;
  isActive: (date: VietnamCalendarDate) => boolean;
  loadBundle: () => Promise<SeasonalThemeBundle>;
}

/** Public seasonal theme state exposed through SeasonalThemeContext. */
export interface SeasonalThemeState {
  configValue: SeasonalConfigValue;
  activeTheme: SeasonalThemeDescriptor | null;
  activeSlots: SeasonalThemeSlots | null;
  isThemeBundleLoaded: boolean;
  calendarDate: VietnamCalendarDate;
  effectMode: AmbientEffectMode;
  prefersReducedMotion: boolean;
  cycleEffectMode: () => void;
  setEffectMode: (mode: AmbientEffectMode) => void;
}
