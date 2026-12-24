import './christmas.css';

import type { SeasonalThemeBundle } from '../../types/seasonal.types';
import { ChristmasBrandLogo } from './components/ChristmasBrandLogo';
import { ChristmasHeaderDecor } from './components/ChristmasHeaderDecor';
import { FestiveGreetingBadge } from './components/FestiveGreetingBadge';
import { LoginChristmasBadge } from './components/LoginChristmasBadge';
import { LoginWinterCornerScene } from './components/LoginWinterCornerScene';
import { LoginWreathOverlay } from './components/LoginWreathOverlay';
import { PeekingReindeerOverlay } from './components/PeekingReindeerOverlay';
import { SantaHatAccent } from './components/SantaHatAccent';
import { SnowfallCanvas } from './components/SnowfallCanvas';
import { SnowModeToggleButton } from './components/SnowModeToggleButton';
import { WavingSnowmanWidget } from './components/WavingSnowmanWidget';
import { WinterCabinDioramaCard } from './components/WinterCabinDioramaCard';

const christmasThemeBundle: SeasonalThemeBundle = {
  slots: {
    Backdrop: SnowfallCanvas,
    HeaderDecor: ChristmasHeaderDecor,
    BrandLogo: ChristmasBrandLogo,
    EffectToggle: SnowModeToggleButton,
    SidebarCard: WinterCabinDioramaCard,
    GreetingBadge: FestiveGreetingBadge,
    CardDecoratorOverlay: PeekingReindeerOverlay,
    cardDecoratorWrapperClassName: 'relative mt-6 lg:mt-0 min-w-0',
    LoginScene: LoginWinterCornerScene,
    LoginCardOverlay: LoginWreathOverlay,
    LoginBadge: LoginChristmasBadge,
    FabCompanion: WavingSnowmanWidget,
    FabAccent: SantaHatAccent,
  },
};

export default christmasThemeBundle;
