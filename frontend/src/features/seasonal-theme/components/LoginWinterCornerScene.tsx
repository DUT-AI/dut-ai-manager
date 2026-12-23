/**
 * Bottom-right winter snow hill scene with a decorated pine tree, two gift
 * boxes, and a snowman rendered behind the LoginPage card on md+ viewports.
 */
export function LoginWinterCornerScene() {
  return (
    <div
      className="hidden md:block fixed bottom-0 right-0 w-[46%] max-w-[560px] h-56 pointer-events-none z-0"
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 560 220"
        className="w-full h-full"
        preserveAspectRatio="xMaxYMax slice"
        aria-hidden="true"
      >
        {/* Snow hills */}
        <path
          d="M0 190 Q140 120 290 165 Q440 200 560 115 L560 220 L0 220 Z"
          fill="#e0f2fe"
          opacity="0.55"
        />
        <path
          d="M40 220 Q190 140 360 182 Q475 205 560 150 L560 220 Z"
          fill="#f1f5f9"
        />

        {/* Decorated pine tree */}
        <g transform="translate(275, 118)">
          <path d="M26 0 8 28h9L2 54h48L35 28h9L26 0z" fill="#0f766e" />
          <rect x="22" y="54" width="8" height="12" fill="#78350f" />
          <circle cx="26" cy="2" r="3.5" fill="#fbbf24" />
          <circle cx="19" cy="36" r="2.6" fill="#f87171" />
          <circle cx="34" cy="44" r="2.6" fill="#fde68a" />
        </g>

        {/* Gift boxes */}
        <g transform="translate(338, 162)">
          <rect x="0" y="6" width="22" height="20" rx="3" fill="#e11d48" />
          <rect x="9" y="6" width="4" height="20" fill="#fde68a" />
          <rect x="0" y="14" width="22" height="4" fill="#fde68a" />
        </g>
        <g transform="translate(364, 170)">
          <rect x="0" y="4" width="18" height="16" rx="2.5" fill="#059669" />
          <rect x="7" y="4" width="3.5" height="16" fill="#fef3c7" />
          <rect x="0" y="10" width="18" height="3.5" fill="#fef3c7" />
        </g>

        {/* Snowman */}
        <g transform="translate(432, 102) scale(1.18)">
          <circle
            cx="32"
            cy="59"
            r="17"
            fill="#ffffff"
            stroke="#cbd5e1"
            strokeWidth="1.4"
          />
          <circle
            cx="32"
            cy="31"
            r="12.5"
            fill="#ffffff"
            stroke="#cbd5e1"
            strokeWidth="1.4"
          />
          <circle cx="28" cy="28" r="1.8" fill="#1e293b" />
          <circle cx="36" cy="28" r="1.8" fill="#1e293b" />
          <path d="M32 31 L43 33.5 L32 35 Z" fill="#f97316" />
          <rect x="20" y="41" width="24" height="5.5" rx="2.75" fill="#dc2626" />
          <rect x="19" y="18" width="26" height="3.8" rx="1.9" fill="#1e293b" />
          <rect x="23" y="6" width="18" height="13" rx="2" fill="#0f172a" />
        </g>
      </svg>
    </div>
  );
}
