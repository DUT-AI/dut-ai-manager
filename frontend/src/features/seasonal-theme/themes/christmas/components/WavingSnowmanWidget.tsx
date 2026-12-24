import { useState } from 'react';
import type { SeasonalFabCompanionProps } from '../../../types/seasonal.types';
import { SNOWMAN_WISHES } from '../constants';

/**
 * Interactive waving snowman positioned beside the FloatingChatButton.
 * Clicking cycles through festive DUT AI wishes in a speech bubble and
 * triggers a subtle hop; opening the chat popover automatically hides the bubble.
 */
export function WavingSnowmanWidget({ chatOpen }: SeasonalFabCompanionProps) {
  const [wishIndex, setWishIndex] = useState<number | null>(null);
  const [isHopping, setIsHopping] = useState(false);
  const [prevChatOpen, setPrevChatOpen] = useState(chatOpen);

  if (chatOpen !== prevChatOpen) {
    setPrevChatOpen(chatOpen);
    if (chatOpen) {
      setWishIndex(null);
    }
  }

  const activeWish =
    !chatOpen && wishIndex !== null ? SNOWMAN_WISHES[wishIndex] : null;

  const handleClick = () => {
    if (chatOpen) {
      return;
    }
    setIsHopping(true);
    setWishIndex((prev) => {
      if (prev === null) {
        return 0;
      }
      return prev + 1 >= SNOWMAN_WISHES.length ? null : prev + 1;
    });
  };

  return (
    <div className="relative flex items-end shrink-0">
      {activeWish && (
        <div
          role="status"
          aria-live="polite"
          data-testid="snowman-wish-bubble"
          className="absolute bottom-full right-0 mb-2 w-[220px] sm:w-[240px] max-w-[220px] sm:max-w-[240px] bg-white border border-sky-200 shadow-xl rounded-2xl rounded-br-sm px-3 py-2 text-xs text-slate-800 leading-snug pointer-events-none"
        >
          {activeWish.text}
        </div>
      )}

      <button
        type="button"
        data-testid="snowman-widget-button"
        aria-label="Mở lời chúc Giáng sinh từ người tuyết"
        disabled={chatOpen}
        onClick={handleClick}
        onAnimationEnd={() => setIsHopping(false)}
        className={`w-11 h-13 sm:w-12 sm:h-14 ${
          chatOpen ? 'cursor-default' : 'cursor-pointer hover:scale-105'
        } focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary transition-transform shrink-0 ${
          isHopping ? 'seasonal-snowman-hop' : ''
        }`}
      >
        <svg
          viewBox="0 0 68 82"
          className="w-full h-full overflow-visible drop-shadow-md"
          aria-hidden="true"
        >
          {/* Ground shadow */}
          <ellipse cx="32" cy="77" rx="18" ry="3.5" fill="rgba(15,23,42,0.14)" />

          {/* Left stick arm */}
          <path
            d="M19 47 L7 40 M10 42 L6 45"
            stroke="#78350f"
            strokeWidth="2.4"
            strokeLinecap="round"
            fill="none"
          />

          {/* Right waving arm */}
          <g className="seasonal-snowman-arm">
            <path
              d="M45 46 L59 35 M55 38 L61 40 M56 37 L57 31"
              stroke="#78350f"
              strokeWidth="2.4"
              strokeLinecap="round"
              fill="none"
            />
          </g>

          {/* Lower snowball */}
          <circle
            cx="32"
            cy="59"
            r="17"
            fill="#ffffff"
            stroke="#cbd5e1"
            strokeWidth="1.5"
          />

          {/* Buttons */}
          <circle cx="32" cy="55" r="2" fill="#1e293b" />
          <circle cx="32" cy="63" r="2" fill="#1e293b" />

          {/* Head */}
          <circle
            cx="32"
            cy="31"
            r="12.5"
            fill="#ffffff"
            stroke="#cbd5e1"
            strokeWidth="1.5"
          />

          {/* Rosy cheeks */}
          <circle cx="25" cy="34" r="2.2" fill="#fda4af" opacity="0.65" />
          <circle cx="39" cy="34" r="2.2" fill="#fda4af" opacity="0.65" />

          {/* Eyes */}
          <circle cx="28" cy="28" r="1.8" fill="#1e293b" />
          <circle cx="36" cy="28" r="1.8" fill="#1e293b" />

          {/* Carrot nose */}
          <path d="M32 31 L43 33.5 L32 35 Z" fill="#f97316" />

          {/* Smile */}
          <path
            d="M27.5 37 Q32 40 36.5 37"
            fill="none"
            stroke="#334155"
            strokeWidth="1.2"
            strokeLinecap="round"
          />

          {/* Cozy red scarf */}
          <rect x="20" y="41" width="24" height="5.5" rx="2.75" fill="#dc2626" />
          <path d="M36 44 L40 56 L33 56 L31 44 Z" fill="#dc2626" />
          <rect
            x="32.5"
            y="51.5"
            width="7.2"
            height="1.6"
            rx="0.8"
            fill="#fde68a"
          />

          {/* Top hat */}
          <rect x="19" y="18" width="26" height="3.8" rx="1.9" fill="#1e293b" />
          <rect x="23" y="6" width="18" height="13" rx="2" fill="#0f172a" />
          <rect x="23" y="14.5" width="18" height="3" fill="#dc2626" />
        </svg>
      </button>
    </div>
  );
}
