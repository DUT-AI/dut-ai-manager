import { Button, Tooltip } from 'antd';
import { Snowflake } from 'lucide-react';
import { useSeasonalTheme } from '../../../context/seasonalThemeContextState';
import type { AmbientEffectMode } from '../../../types/seasonal.types';

const SNOW_MODE_LABELS: Record<AmbientEffectMode, string> = {
  full: 'Chế độ tuyết: Toàn trang nhẹ. Bấm để chuyển sang Chỉ trong thanh tiêu đề',
  header: 'Chế độ tuyết: Chỉ trong thanh tiêu đề. Bấm để tắt hiệu ứng',
  off: 'Chế độ tuyết: Đã tắt. Bấm để bật Toàn trang nhẹ',
};

const SNOW_MODE_ICON_COLORS: Record<AmbientEffectMode, string> = {
  full: '#e0f2fe',
  header: '#bae6fd',
  off: 'rgba(255, 255, 255, 0.65)',
};

const SNOW_MODE_BUTTON_STYLES: Record<AmbientEffectMode, string> = {
  full: 'border-sky-300/60 bg-sky-400/20 hover:!bg-sky-400/30 shadow-[0_0_10px_rgba(125,211,252,0.25)]',
  header: 'border-sky-300/45 bg-sky-400/10 hover:!bg-sky-400/20',
  off: 'border-white/25 hover:!bg-white/10',
};

/**
 * Header control cycling through snowfall modes (full -> header -> off).
 */
export function SnowModeToggleButton() {
  const { effectMode, cycleEffectMode } = useSeasonalTheme();
  const label = SNOW_MODE_LABELS[effectMode];
  const iconColor = SNOW_MODE_ICON_COLORS[effectMode];

  return (
    <Tooltip title={label}>
      <Button
        type="text"
        onClick={cycleEffectMode}
        aria-label={label}
        aria-pressed={effectMode !== 'off'}
        data-testid="snow-mode-toggle"
        style={{ color: iconColor }}
        icon={<Snowflake className="w-4 h-4" color={iconColor} />}
        className={`flex items-center justify-center w-8 h-8 md:w-10 md:h-10 rounded-full border transition-all ${SNOW_MODE_BUTTON_STYLES[effectMode]}`}
      />
    </Tooltip>
  );
}
