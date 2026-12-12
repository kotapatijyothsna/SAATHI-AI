/**
 * SAATHI AI mascot — friendly companion robot drawn in pure SVG.
 * Face follows the cursor through the CSS vars --mx / --my (range -1..1)
 * set by a parent element. Eyes blink, the heart core pulses.
 */
export default function SaathiMascot({ size = 260, className = "" }) {
  return (
    <svg
      className={`saathi-mascot ${className}`}
      width={size}
      height={size * 1.08}
      viewBox="0 0 240 260"
      role="img"
      aria-label="SAATHI AI companion robot"
    >
      <defs>
        <linearGradient id="sm-shell" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="55%" stopColor="#dbe6ff" />
          <stop offset="100%" stopColor="#9fb4e8" />
        </linearGradient>
        <linearGradient id="sm-visor" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#1d3a6e" />
          <stop offset="100%" stopColor="#071733" />
        </linearGradient>
        <linearGradient id="sm-amber" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#fde68a" />
          <stop offset="60%" stopColor="#fbbf24" />
          <stop offset="100%" stopColor="#f59e0b" />
        </linearGradient>
        <radialGradient id="sm-glow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#fbbf24" stopOpacity="0.9" />
          <stop offset="100%" stopColor="#fbbf24" stopOpacity="0" />
        </radialGradient>
        <filter id="sm-neon" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="2.2" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      {/* floor shadow */}
      <ellipse className="sm-shadow" cx="120" cy="248" rx="62" ry="8" fill="#000" opacity="0.35" />

      <g className="sm-body-float">
        {/* antenna */}
        <line x1="120" y1="34" x2="120" y2="54" stroke="#9fb4e8" strokeWidth="5" strokeLinecap="round" />
        <circle cx="120" cy="26" r="16" fill="url(#sm-glow)" className="sm-antenna-glow" />
        <circle cx="120" cy="26" r="7.5" fill="url(#sm-amber)" />

        {/* ears */}
        <rect x="42" y="84" width="20" height="40" rx="9" fill="url(#sm-amber)" />
        <rect x="178" y="84" width="20" height="40" rx="9" fill="url(#sm-amber)" />

        {/* head */}
        <rect x="56" y="52" width="128" height="104" rx="46" fill="url(#sm-shell)" />
        <path d="M78 62 q42 -14 84 0" stroke="#ffffff" strokeWidth="5" strokeLinecap="round" fill="none" opacity="0.8" />

        {/* visor + face that tracks the cursor */}
        <rect x="70" y="74" width="100" height="64" rx="30" fill="url(#sm-visor)" />
        <g className="sm-face">
          <g className="sm-eyes" filter="url(#sm-neon)">
            <path d="M92 106 q10 -13 20 0" stroke="#5eead4" strokeWidth="5" strokeLinecap="round" fill="none" />
            <path d="M128 106 q10 -13 20 0" stroke="#5eead4" strokeWidth="5" strokeLinecap="round" fill="none" />
          </g>
          <path
            d="M106 118 q14 11 28 0"
            stroke="#5eead4"
            strokeWidth="4.5"
            strokeLinecap="round"
            fill="none"
            filter="url(#sm-neon)"
          />
          <circle cx="90" cy="120" r="5" fill="#fb7185" opacity="0.45" />
          <circle cx="150" cy="120" r="5" fill="#fb7185" opacity="0.45" />
        </g>
        <path d="M80 82 q10 -6 24 -6" stroke="#ffffff" strokeWidth="3" strokeLinecap="round" opacity="0.25" fill="none" />

        {/* neck + torso */}
        <rect x="106" y="152" width="28" height="12" rx="5" fill="#9fb4e8" />
        <rect x="74" y="160" width="92" height="72" rx="32" fill="url(#sm-shell)" />

        {/* arms */}
        <g className="sm-arm-left">
          <rect x="52" y="170" width="24" height="46" rx="12" fill="url(#sm-shell)" />
          <circle cx="64" cy="220" r="11" fill="#dbe6ff" />
        </g>
        <g className="sm-arm-right">
          <rect x="164" y="166" width="24" height="46" rx="12" fill="url(#sm-shell)" />
          <circle cx="176" cy="214" r="11" fill="#dbe6ff" />
        </g>

        {/* heart core */}
        <circle cx="120" cy="194" r="24" fill="url(#sm-glow)" className="sm-core-glow" />
        <path
          className="sm-heart"
          d="M120 208 C 100 194, 104 178, 114 178 C 118 178, 120 181, 120 183 C 120 181, 122 178, 126 178 C 136 178, 140 194, 120 208 Z"
          fill="url(#sm-amber)"
        />
      </g>
    </svg>
  );
}
