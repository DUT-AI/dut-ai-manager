import type {
  SeasonalConfigMode,
  SnowfallMode,
  SnowmanWishItem,
} from '../types/seasonal.types';

/** LocalStorage key persisting the user's snowfall preference. */
export const SNOW_MODE_STORAGE_KEY = 'dutai_christmas_snow_mode';

/** Runtime favicon path when Christmas theme is active. */
export const CHRISTMAS_FAVICON_HREF = '/logo-christmas.svg';

/** Default favicon path when seasonal theme is inactive. */
export const DEFAULT_FAVICON_HREF = '/logo.jpg';

/** Active seasonal window bounds in Vietnam timezone (01/12 through 02/01). */
export const CHRISTMAS_WINDOW_START_MONTH = 12;
export const CHRISTMAS_WINDOW_END_MONTH = 1;
export const CHRISTMAS_WINDOW_END_DAY = 2;

/** Allowed values for VITE_SEASONAL_THEME after normalization. */
export const VALID_CONFIG_MODES: readonly SeasonalConfigMode[] = [
  'auto',
  'christmas',
  'off',
];

/** Allowed values for SnowfallMode stored in localStorage. */
export const VALID_SNOW_MODES: readonly SnowfallMode[] = [
  'full',
  'header',
  'off',
];

/** Toggle sequence for the header snowflake button. */
export const SNOW_MODE_CYCLE: readonly SnowfallMode[] = [
  'full',
  'header',
  'off',
];

/** Plain-text festive wishes tailored to DUT AI Club members. */
export const SNOWMAN_WISHES: readonly SnowmanWishItem[] = [
  {
    id: 'wish-clean-build',
    text: 'Chúc team DUT AI mùa Noel chạy code mượt mà, build một lần là xanh!',
  },
  {
    id: 'wish-warm-lab',
    text: 'Giáng sinh ấm áp nhé! Nhớ nghỉ tay uống ly cacao nóng trước khi train model tiếp.',
  },
  {
    id: 'wish-smart-robot',
    text: 'Robot DUT AI gửi bạn thật nhiều năng lượng tích cực cho chặng nước rút cuối năm!',
  },
  {
    id: 'wish-team-spirit',
    text: 'Chúc các thành viên CLB luôn giữ lửa đam mê nghiên cứu AI và gắn kết cùng nhau.',
  },
  {
    id: 'wish-happy-new-year',
    text: 'An lành mùa lễ hội và sẵn sàng bứt phá với thật nhiều ý tưởng mới cùng DUT AI!',
  },
];
