import { useSeasonalTheme } from '../../../context/seasonalThemeContextState';
import { SnowfallCanvas } from './SnowfallCanvas';

const FAIRY_BULB_COUNT = 20;
const FAIRY_BULB_COLORS = ['#fde68a', '#f87171', '#93c5fd', '#6ee7b7'] as const;

const FAIRY_BULBS = Array.from({ length: FAIRY_BULB_COUNT }, (_, index) => {
  const step = 1000 / FAIRY_BULB_COUNT;
  const cx = index * step + step * 0.5;
  const nextX = (index + 1) * step;
  const color = FAIRY_BULB_COLORS[index % FAIRY_BULB_COLORS.length];
  const delay = `${((index * 0.35) % 3).toFixed(2)}s`;
  const duration = `${(2.6 + (index % 3) * 0.4).toFixed(1)}s`;

  return {
    index,
    cx,
    nextX,
    color,
    delay,
    duration,
  };
});

const FAIRY_WIRE_PATH = [
  'M 0 3',
  ...FAIRY_BULBS.map((bulb) => `Q ${bulb.cx} 11 ${bulb.nextX} 3`),
].join(' ');

/**
 * Festive night-sky decorations rendered inside the top Header:
 * optional header-only snowfall, gliding Santa sleigh silhouette,
 * and a bottom-edge fairy-light garland.
 */
export function ChristmasHeaderDecor() {
  const { effectMode } = useSeasonalTheme();

  return (
    <>
      <div className="absolute inset-0 overflow-hidden pointer-events-none z-0">
        {effectMode === 'header' && <SnowfallCanvas variant="header" />}

        <div className="hidden sm:block absolute top-2 left-0 w-36 h-10 pointer-events-none seasonal-sleigh-fly">
          <svg
            viewBox="0 0 180 48"
            className="w-full h-full"
            aria-hidden="true"
          >
            {/* Reins */}
            <path
              d="M62 29 Q92 31 118 25"
              fill="none"
              stroke="rgba(253,230,138,0.65)"
              strokeWidth="1.2"
            />

            {/* Lead reindeer (Rudolph) */}
            <g transform="translate(120, 10)" fill="#fef3c7" opacity="0.92">
              <ellipse cx="18" cy="17" rx="10" ry="5" />
              <circle cx="27" cy="10" r="4.2" />
              <path
                d="M25 6 L22 0 M28 6 L31 1 M26 11 L30 13"
                stroke="#fef3c7"
                strokeWidth="1.4"
                strokeLinecap="round"
              />
              <circle cx="32" cy="11" r="2" fill="#ef4444" />
              <path
                d="M12 20 L8 28 M17 21 L16 29 M22 20 L25 28 M25 20 L30 26"
                stroke="#fef3c7"
                strokeWidth="1.6"
                strokeLinecap="round"
              />
            </g>

            {/* Second reindeer */}
            <g transform="translate(82, 13)" fill="#e0f2fe" opacity="0.88">
              <ellipse cx="17" cy="16" rx="9.5" ry="4.8" />
              <circle cx="26" cy="9.5" r="4" />
              <path
                d="M24 6 L21 0 M27 6 L30 1"
                stroke="#e0f2fe"
                strokeWidth="1.4"
                strokeLinecap="round"
              />
              <path
                d="M11 19 L7 27 M16 20 L15 28 M21 19 L24 27 M24 19 L29 25"
                stroke="#e0f2fe"
                strokeWidth="1.6"
                strokeLinecap="round"
              />
            </g>

            {/* Santa & sleigh */}
            <g transform="translate(10, 8)">
              <path
                d="M2 30 Q8 34 46 31 Q54 30 56 24"
                fill="none"
                stroke="#fde68a"
                strokeWidth="2"
                strokeLinecap="round"
              />
              <path
                d="M8 18 L12 28 L44 28 L52 17 Q42 20 34 20 L20 20 Z"
                fill="#dc2626"
                opacity="0.92"
              />
              <circle cx="19" cy="15" r="6" fill="#059669" />
              <circle cx="24" cy="13" r="4" fill="#fbbf24" />
              <circle cx="34" cy="13" r="4.5" fill="#fef3c7" />
              <path d="M30 11 L35 3 L41 11 Z" fill="#dc2626" />
              <circle cx="35" cy="3" r="1.8" fill="#ffffff" />
            </g>

            {/* Sparkle trail */}
            <circle cx="6" cy="24" r="1.4" fill="#fde68a" opacity="0.7" />
            <circle cx="0" cy="20" r="1" fill="#e0f2fe" opacity="0.55" />
          </svg>
        </div>
      </div>

      {/* Bottom-edge fairy lights garland */}
      <div className="absolute -bottom-3.5 left-0 right-0 h-5 pointer-events-none z-20 overflow-hidden">
        <svg
          viewBox="0 0 1000 20"
          preserveAspectRatio="none"
          className="w-full h-full"
          aria-hidden="true"
        >
          <path
            d={FAIRY_WIRE_PATH}
            fill="none"
            stroke="rgba(148,163,184,0.45)"
            strokeWidth="1.2"
          />
        </svg>
        {FAIRY_BULBS.map((bulb) => (
          <span
            key={bulb.index}
            aria-hidden="true"
            className="absolute -translate-x-1/2 -translate-y-1/2 w-3 h-3 rounded-full seasonal-fairy-bulb"
            style={{
              left: `${(bulb.cx / 1000) * 100}%`,
              top: '52.5%',
              background: `radial-gradient(circle, ${bulb.color} 0%, ${bulb.color} 38%, ${bulb.color}40 62%, transparent 100%)`,
              boxShadow: `0 0 6px ${bulb.color}80`,
              animationDelay: bulb.delay,
              animationDuration: bulb.duration,
            }}
          />
        ))}
      </div>
    </>
  );
}
