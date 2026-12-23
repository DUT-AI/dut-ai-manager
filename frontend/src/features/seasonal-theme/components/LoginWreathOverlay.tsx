/**
 * Pine-and-bow Christmas wreath pinned at the top-left corner of the Login Card.
 */
export function LoginWreathOverlay() {
  return (
    <div
      className="absolute -top-6 -left-4 md:-left-6 w-14 h-14 sm:w-16 sm:h-16 pointer-events-none z-30 drop-shadow-md"
      aria-hidden="true"
    >
      <svg viewBox="0 0 80 80" className="w-full h-full" aria-hidden="true">
        {/* Outer pine ring */}
        <circle
          cx="40"
          cy="40"
          r="24"
          fill="none"
          stroke="#15803d"
          strokeWidth="12"
        />
        <circle
          cx="40"
          cy="40"
          r="24"
          fill="none"
          stroke="#166534"
          strokeWidth="10"
          strokeDasharray="6 5"
        />
        <circle
          cx="40"
          cy="40"
          r="24"
          fill="none"
          stroke="#22c55e"
          strokeWidth="4"
          strokeDasharray="3 8"
          opacity="0.7"
        />

        {/* Berries & gold beads */}
        <circle cx="22" cy="28" r="2.8" fill="#dc2626" />
        <circle cx="19" cy="33" r="2.4" fill="#dc2626" />
        <circle cx="58" cy="29" r="2.8" fill="#dc2626" />
        <circle cx="61" cy="34" r="2.2" fill="#fde68a" />
        <circle cx="40" cy="64" r="2.8" fill="#fde68a" />
        <circle cx="24" cy="54" r="2.5" fill="#fde68a" />
        <circle cx="56" cy="54" r="2.5" fill="#dc2626" />

        {/* Festive red bow */}
        <path
          d="M40 16 C32 6, 20 12, 26 20 C30 24, 36 20, 40 16 Z"
          fill="#dc2626"
        />
        <path
          d="M40 16 C48 6, 60 12, 54 20 C50 24, 44 20, 40 16 Z"
          fill="#dc2626"
        />
        <path d="M37 18 L31 32 L36 30 L39 20 Z" fill="#b91c1c" />
        <path d="M43 18 L49 32 L44 30 L41 20 Z" fill="#b91c1c" />
        <circle
          cx="40"
          cy="17"
          r="4"
          fill="#ef4444"
          stroke="#991b1b"
          strokeWidth="1"
        />
      </svg>
    </div>
  );
}
