import { Button, Tooltip } from 'antd';
import { Snowflake } from 'lucide-react';
import { useSeasonalTheme } from '../context/SeasonalThemeContext';
import type { SnowfallMode } from '../types/seasonal.types';

const SNOW_MODE_LABELS: Record<SnowfallMode, string> = {
  full: 'Chế độ tuyết: Toàn trang nhẹ. Bấm để chuyển sang Chỉ trong thanh tiêu đề',
  header: 'Chế độ tuyết: Chỉ trong thanh tiêu đề. Bấm để tắt hiệu ứng',
  off: 'Chế độ tuyết: Đã tắt. Bấm để bật Toàn trang nhẹ',
};

const SNOW_MODE_BUTTON_STYLES: Record<SnowfallMode, string> = {
  full: 'border-sky-300/60 bg-sky-400/20 text-sky-100 hover:!bg-sky-400/30 hover:!text-white shadow-[0_0_10px_rgba(125,211,252,0.25)]',
  header:
    'border-sky-300/45 bg-sky-400/10 text-sky-200 hover:!bg-sky-400/20 hover:!text-white',
  off: 'border-white/20 text-white/70 hover:!bg-white/10 hover:!text-white',
};

/**
 * Header control cycling through snowfall modes (full -> header -> off).
 */
export function SnowModeToggleButton() {
  const { snowMode, cycleSnowMode } = useSeasonalTheme();
  const label = SNOW_MODE_LABELS[snowMode];

  return (
    <Tooltip title={label}>
      <Button
        type="text"
        onClick={cycleSnowMode}
        aria-label={label}
        aria-pressed={snowMode !== 'off'}
        data-testid="snow-mode-toggle"
        icon={<Snowflake className="w-4 h-4" />}
        className={`flex items-center justify-center w-8 h-8 md:w-10 md:h-10 rounded-full border transition-all ${SNOW_MODE_BUTTON_STYLES[snowMode]}`}
      />
    </Tooltip>
  );
}
