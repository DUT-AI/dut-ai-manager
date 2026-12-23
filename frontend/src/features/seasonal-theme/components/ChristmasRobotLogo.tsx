interface ChristmasRobotLogoProps {
  className?: string;
}

/**
 * Inline SVG mascot of the DUT AI robot wearing a tilted red Santa hat
 * and a festive scarf with a warm gold stripe.
 */
export function ChristmasRobotLogo({
  className = 'w-full h-full',
}: ChristmasRobotLogoProps) {
  return (
    <svg
      viewBox="0 0 100 100"
      className={className}
      role="img"
      aria-label="DUT AI Manager Christmas Logo"
    >
      {/* V-shaped antennae softly dimmed behind the Santa hat */}
      <g
        stroke="#0a2e6c"
        strokeWidth="3.2"
        strokeLinecap="round"
        fill="none"
        opacity="0.2"
      >
        <path d="M48 24 Q45 15 40 12" />
        <path d="M52 24 Q55 15 60 12" />
      </g>
      <circle cx="39" cy="11" r="3.6" fill="#0a2e6c" opacity="0.2" />
      <circle cx="61" cy="11" r="3.6" fill="#0a2e6c" opacity="0.2" />

      {/* Right straight antenna */}
      <line
        x1="78"
        y1="45"
        x2="78"
        y2="21"
        stroke="#0a2e6c"
        strokeWidth="3.2"
        strokeLinecap="round"
      />
      <circle cx="78" cy="19" r="3.8" fill="#0a2e6c" />

      {/* Ears */}
      <circle cx="22" cy="48" r="7.2" fill="#0a2e6c" />
      <circle cx="78" cy="48" r="7.2" fill="#0a2e6c" />

      {/* Legs */}
      <ellipse cx="42" cy="87" rx="6.2" ry="7.2" fill="#0a2e6c" />
      <ellipse cx="56" cy="87" rx="6.2" ry="7.2" fill="#0a2e6c" />

      {/* Arms */}
      <path d="M35 69 L28 77 L34 80 L40 73 Z" fill="#0a2e6c" />
      <path d="M65 69 L72 77 L66 80 L60 73 Z" fill="#0a2e6c" />

      {/* Belly */}
      <ellipse cx="50" cy="76" rx="15" ry="11.5" fill="#0a2e6c" />
      <ellipse cx="49" cy="77" rx="11" ry="7.8" fill="#ffffff" />
      <ellipse cx="44" cy="77" rx="3" ry="4.1" fill="#0a2e6c" />

      {/* Head & visor */}
      <ellipse cx="50" cy="46" rx="28" ry="24.5" fill="#0a2e6c" />
      <ellipse cx="50" cy="46" rx="23" ry="19.5" fill="#ffffff" />
      <rect x="30" y="34" width="38" height="24" rx="12" fill="#0a2e6c" />

      {/* Eyes */}
      <ellipse cx="41" cy="46" rx="4.2" ry="6.2" fill="#ffffff" />
      <ellipse cx="55.5" cy="46" rx="4.2" ry="6.2" fill="#ffffff" />

      {/* Festive red scarf with gold stripe */}
      <g>
        <path
          d="M35 66 C44 70, 56 70, 65 66 L64 73 C55 77, 45 77, 36 73 Z"
          fill="#dc2626"
        />
        <path d="M56 70 L61 84 L53 84 L50 72 Z" fill="#dc2626" />
        <rect x="52.5" y="79" width="8.5" height="2" rx="1" fill="#fde68a" />
      </g>

      {/* Tilted red Santa hat */}
      <g transform="rotate(-14 44 26)">
        <path
          d="M21 29 C24 8, 52 5, 69 20 C60 20, 54 24, 52 29 Z"
          fill="#dc2626"
        />
        <rect
          x="18"
          y="25"
          width="38"
          height="9"
          rx="4.5"
          fill="#f8fafc"
          stroke="#cbd5e1"
          strokeWidth="1.3"
        />
        <circle
          cx="71"
          cy="21"
          r="5.5"
          fill="#f8fafc"
          stroke="#cbd5e1"
          strokeWidth="1.3"
        />
      </g>
    </svg>
  );
}
