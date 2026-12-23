/**
 * Small tilted red Santa hat SVG accent perched on top of the FloatingChatButton.
 */
export function SantaHatAccent() {
  return (
    <span
      className="absolute -top-4 -right-2.5 w-9 h-9 pointer-events-none z-10"
      aria-hidden="true"
    >
      <svg viewBox="0 0 48 40" className="w-full h-full" aria-hidden="true">
        <g transform="rotate(14 24 22)">
          <path
            d="M8 26 C10 6, 30 4, 41 18 C35 19, 31 22, 30 26 Z"
            fill="#dc2626"
          />
          <rect
            x="5"
            y="22"
            width="27"
            height="7.5"
            rx="3.75"
            fill="#ffffff"
            stroke="#e2e8f0"
            strokeWidth="1.2"
          />
          <circle
            cx="42"
            cy="19"
            r="4.5"
            fill="#ffffff"
            stroke="#e2e8f0"
            strokeWidth="1.2"
          />
        </g>
      </svg>
    </span>
  );
}
