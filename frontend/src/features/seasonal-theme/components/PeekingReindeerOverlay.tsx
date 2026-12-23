import type { ReactNode } from 'react';

interface PeekingReindeerOverlayProps {
  children: ReactNode;
}

/**
 * Wraps a dashboard summary card with Rudolph peeking over the top-right edge.
 * His red nose glows softly on hover while keeping card content completely unobstructed.
 */
export function PeekingReindeerOverlay({
  children,
}: PeekingReindeerOverlayProps) {
  return (
    <div className="relative mt-6 lg:mt-0">
      <div
        className="absolute -top-9 right-4 w-16 h-12 z-20 cursor-pointer seasonal-peeking-reindeer"
        aria-hidden="true"
      >
        <svg
          viewBox="0 0 80 58"
          className="w-full h-full overflow-visible"
          aria-hidden="true"
        >
          {/* Antlers */}
          <g
            stroke="#78350f"
            strokeWidth="3.2"
            strokeLinecap="round"
            strokeLinejoin="round"
            fill="none"
          >
            <path d="M27 22 L20 9 M22 14 L14 13 M24 17 L28 8" />
            <path d="M53 22 L60 9 M58 14 L66 13 M56 17 L52 8" />
          </g>

          {/* Ears */}
          <ellipse
            cx="18"
            cy="27"
            rx="7"
            ry="4"
            transform="rotate(-24 18 27)"
            fill="#92400e"
          />
          <ellipse
            cx="18"
            cy="27"
            rx="4"
            ry="2"
            transform="rotate(-24 18 27)"
            fill="#f59e0b"
            opacity="0.35"
          />
          <ellipse
            cx="62"
            cy="27"
            rx="7"
            ry="4"
            transform="rotate(24 62 27)"
            fill="#92400e"
          />
          <ellipse
            cx="62"
            cy="27"
            rx="4"
            ry="2"
            transform="rotate(24 62 27)"
            fill="#f59e0b"
            opacity="0.35"
          />

          {/* Head */}
          <ellipse cx="40" cy="36" rx="18" ry="16" fill="#a16207" />
          <ellipse
            cx="40"
            cy="40"
            rx="12"
            ry="9"
            fill="#fef3c7"
            opacity="0.88"
          />

          {/* Eyes */}
          <circle cx="33" cy="31" r="2.6" fill="#1e293b" />
          <circle cx="47" cy="31" r="2.6" fill="#1e293b" />
          <circle cx="33.8" cy="30.2" r="0.8" fill="#ffffff" />
          <circle cx="47.8" cy="30.2" r="0.8" fill="#ffffff" />

          {/* Rudolph red nose */}
          <circle
            className="seasonal-rudolph-nose"
            cx="40"
            cy="39"
            r="4.8"
            fill="#dc2626"
          />
          <circle cx="38.6" cy="37.6" r="1.4" fill="#fecaca" />

          {/* Smile */}
          <path
            d="M36 45 Q40 48 44 45"
            fill="none"
            stroke="#78350f"
            strokeWidth="1.5"
            strokeLinecap="round"
          />

          {/* Cute hooves gripping card top border */}
          <ellipse cx="22" cy="51" rx="6" ry="4.2" fill="#78350f" />
          <ellipse cx="58" cy="51" rx="6" ry="4.2" fill="#78350f" />
          <path d="M22 49 v4 M58 49 v4" stroke="#451a03" strokeWidth="1" />
        </svg>
      </div>

      <div className="relative z-10">{children}</div>
    </div>
  );
}
