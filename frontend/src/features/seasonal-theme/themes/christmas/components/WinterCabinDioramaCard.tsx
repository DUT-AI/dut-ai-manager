import { Tag } from 'antd';
import { useSeasonalTheme } from '../../../context/seasonalThemeContextState';
import { getChristmasCountdown } from '../calendar';
import { ChristmasRobotLogo } from './ChristmasRobotLogo';

/**
 * Cozy Arctic night-sky cabin diorama card rendered at the bottom of the
 * Dashboard sidebar when the Christmas theme is active, preserving the
 * ONLINE status indicator alongside the Vietnam-calendar Christmas countdown.
 */
export function WinterCabinDioramaCard() {
  const { calendarDate } = useSeasonalTheme();
  const countdown = getChristmasCountdown(calendarDate);

  return (
    <div
      data-testid="winter-cabin-diorama"
      className="relative rounded-2xl overflow-hidden border border-indigo-900/20 shadow-sm text-white"
      style={{
        background:
          'linear-gradient(180deg, #0f172a 0%, #1e1b4b 72%, #312e81 100%)',
      }}
    >
      <svg
        viewBox="0 0 220 92"
        className="w-full h-22 block"
        aria-hidden="true"
      >
        {/* Twinkling stars */}
        <circle
          cx="18"
          cy="16"
          r="1.3"
          fill="#fde68a"
          className="seasonal-twinkle"
        />
        <circle
          cx="52"
          cy="10"
          r="1.1"
          fill="#e0f2fe"
          className="seasonal-twinkle"
          style={{ animationDelay: '0.7s' }}
        />
        <circle
          cx="110"
          cy="13"
          r="1.3"
          fill="#ffffff"
          className="seasonal-twinkle"
          style={{ animationDelay: '1.3s' }}
        />
        <circle
          cx="148"
          cy="20"
          r="1.1"
          fill="#fde68a"
          className="seasonal-twinkle"
          style={{ animationDelay: '0.4s' }}
        />

        {/* Crescent moon */}
        <circle cx="186" cy="18" r="8" fill="#fef3c7" />
        <circle cx="189.5" cy="15.5" r="7" fill="#171740" />

        {/* Cozy chimney smoke */}
        <circle
          className="seasonal-smoke-puff"
          cx="101"
          cy="36"
          r="3"
          fill="#e2e8f0"
        />
        <circle
          className="seasonal-smoke-puff"
          cx="104"
          cy="31"
          r="3.4"
          fill="#f1f5f9"
          style={{ animationDelay: '1.1s' }}
        />

        {/* Snow hills */}
        <path
          d="M0 70 Q58 49 118 65 Q172 78 220 56 L220 92 L0 92 Z"
          fill="#cbd5e1"
          opacity="0.38"
        />
        <path
          d="M0 72 Q65 54 134 71 Q180 82 220 62 L220 92 L0 92 Z"
          fill="#f8fafc"
        />

        {/* Cozy wooden cabin */}
        <g transform="translate(76, 39)">
          <rect x="22" y="-1" width="6" height="10" fill="#7c2d12" />
          <polygon points="-3,13 17,0 37,13" fill="#991b1b" />
          <path
            d="M-3 13 L17 0 L37 13"
            fill="none"
            stroke="#f8fafc"
            strokeWidth="2.6"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <rect x="2" y="13" width="30" height="18" rx="1.5" fill="#92400e" />
          {/* Warm glowing window */}
          <rect x="7" y="17" width="8" height="7" rx="1" fill="#fde68a" />
          <path d="M11 17 v7 M7 20.5 h8" stroke="#b45309" strokeWidth="0.9" />
          {/* Door */}
          <rect x="20" y="19" width="7" height="12" rx="1" fill="#451a03" />
          <circle cx="22" cy="25" r="0.8" fill="#fbbf24" />
        </g>

        {/* Decorated pine trees */}
        <g transform="translate(16, 36)">
          <path d="M12 0 4 14h4L2 26h20l-6-12h4L12 0z" fill="#0f766e" />
          <rect x="10.2" y="26" width="3.6" height="5" fill="#78350f" />
          <circle cx="12" cy="1" r="1.8" fill="#fde68a" />
          <circle cx="9" cy="18" r="1.2" fill="#f87171" />
          <circle cx="15" cy="22" r="1.2" fill="#fde68a" />
        </g>
        <g transform="translate(42, 46) scale(0.72)">
          <path d="M12 0 4 14h4L2 26h20l-6-12h4L12 0z" fill="#115e59" />
          <rect x="10.2" y="26" width="3.6" height="5" fill="#78350f" />
          <circle cx="12" cy="1" r="1.8" fill="#fde68a" />
        </g>
      </svg>

      {/* Robot mascot perched on the right */}
      <div
        className="absolute right-3 top-7 w-12 h-12 rounded-full bg-white p-0.5 shadow-md border border-sky-200/70 pointer-events-none"
        aria-hidden="true"
      >
        <ChristmasRobotLogo />
      </div>

      {/* Footer with ONLINE badge + countdown */}
      <div className="px-3 pb-3 pt-1.5 bg-slate-50 text-slate-800 space-y-1.5">
        <div className="flex items-center justify-between">
          <Tag
            color="success"
            className="m-0 rounded-full px-3 text-[10px] font-bold"
          >
            ONLINE
          </Tag>
          <span className="flex h-2 w-2 relative">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2 w-2 bg-green-500" />
          </span>
        </div>
        <div className="text-xs font-medium text-indigo-800 flex items-center justify-between gap-1">
          <span data-testid="christmas-countdown-label">{countdown.label}</span>
          <span aria-hidden="true">🏠🎄</span>
        </div>
      </div>
    </div>
  );
}
