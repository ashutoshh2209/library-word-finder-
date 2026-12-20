/**
 * Lightweight inline SVG brand marks, editorial illustrations, and micro-icons.
 * Zero readable prose or fake text excerpts — abstract geometric motifs only.
 */

const JACKET_PALETTES = [
  { bg: "#7C2D2D", spine: "#581D1D", foil: "#F3D9B1" }, // Oxblood
  { bg: "#1E4D45", spine: "#13352F", foil: "#E4ECE7" }, // Forest teal
  { bg: "#2B3E5A", spine: "#1B283C", foil: "#DCE6F2" }, // Slate navy
  { bg: "#7A542E", spine: "#563A1F", foil: "#F6E8CC" }, // Ochre leather
  { bg: "#4F3557", spine: "#35213B", foil: "#EDE0F0" }, // Archival plum
  { bg: "#33302E", spine: "#1F1D1B", foil: "#E6DED3" }, // Charcoal cloth
] as const;

export interface JacketStyle {
  bg: string;
  spine: string;
  foil: string;
  glyphVariant: number;
}

function hashIsbn(isbn13: string): number {
  let h = 2166136261;
  for (let i = 0; i < isbn13.length; i += 1) {
    h ^= isbn13.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return Math.abs(h);
}

/** Deterministic archival jacket color & geometric emblem variant from ISBN-13. */
export function getJacketStyle(isbn13: string): JacketStyle {
  const hash = hashIsbn(isbn13);
  const palette = JACKET_PALETTES[hash % JACKET_PALETTES.length];
  return {
    bg: palette.bg,
    spine: palette.spine,
    foil: palette.foil,
    glyphVariant: Math.floor(hash / JACKET_PALETTES.length) % 5,
  };
}

/** Compact geometric logo fusing an open-book spread with 3 index pulse bars. */
export function BrandMark({ className = "brand-mark" }: { className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 36 36"
      fill="none"
      aria-hidden="true"
    >
      <rect width="36" height="36" rx="9" fill="var(--accent)" />
      <rect
        x="2.5"
        y="2.5"
        width="31"
        height="31"
        rx="7"
        stroke="var(--accent-contrast)"
        strokeOpacity="0.22"
      />
      <path
        d="M7 11.5C7 9.84 8.34 8.5 10 8.5H15C16.38 8.5 17.55 9.34 18 10.5C18.45 9.34 19.62 8.5 21 8.5H26C27.66 8.5 29 9.84 29 11.5V24.5C29 26.16 27.66 27.5 26 27.5H21C19.68 27.5 18.55 28.25 18 29.35C17.45 28.25 16.32 27.5 15 27.5H10C8.34 27.5 7 26.16 7 24.5V11.5Z"
        fill="#FAF6F0"
      />
      <line x1="18" y1="10.5" x2="18" y2="28" stroke="#9B2C2C" strokeOpacity="0.3" strokeWidth="1" />
      <rect x="10" y="13.5" width="5.2" height="1.4" rx="0.7" fill="#61584F" fillOpacity="0.45" />
      <rect x="10" y="17.1" width="4.1" height="1.4" rx="0.7" fill="#61584F" fillOpacity="0.32" />
      <rect x="10" y="20.7" width="5.5" height="1.4" rx="0.7" fill="#61584F" fillOpacity="0.45" />
      <rect x="20.6" y="17.5" width="1.8" height="6.8" rx="0.9" fill="#1F5A54" />
      <rect x="23.2" y="13.2" width="1.8" height="11.1" rx="0.9" fill="#9B2C2C" />
      <rect x="25.8" y="15.4" width="1.8" height="8.9" rx="0.9" fill="#B45309" />
    </svg>
  );
}

/** Editorial layered index-card illustration for the landing hero (abstract rules only). */
export function HeroIndexGraphic() {
  return (
    <div className="hero-graphic" aria-hidden="true">
      <svg viewBox="0 0 360 270" fill="none" className="hero-svg">
        <defs>
          <linearGradient id="hero-card-grad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="var(--surface)" stopOpacity="0.98" />
            <stop offset="100%" stopColor="var(--surface-alt)" stopOpacity="0.92" />
          </linearGradient>
          <linearGradient id="hero-scan-grad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="var(--accent)" stopOpacity="0" />
            <stop offset="50%" stopColor="var(--accent)" stopOpacity="0.22" />
            <stop offset="100%" stopColor="var(--accent)" stopOpacity="0" />
          </linearGradient>
          <clipPath id="hero-front-clip">
            <rect x="52" y="42" width="248" height="186" rx="14" />
          </clipPath>
        </defs>

        {/* Ambient archival halos */}
        <circle cx="290" cy="70" r="56" fill="var(--secondary)" fillOpacity="0.08" />
        <circle cx="72" cy="212" r="46" fill="var(--accent)" fillOpacity="0.08" />

        {/* Back card 1 */}
        <g transform="rotate(-7 180 135)">
          <rect
            x="48"
            y="42"
            width="244"
            height="178"
            rx="14"
            fill="var(--surface-alt)"
            stroke="var(--border)"
            strokeWidth="1.2"
          />
          <rect x="70" y="64" width="60" height="5" rx="2.5" fill="var(--border-strong)" fillOpacity="0.5" />
          <rect x="70" y="84" width="180" height="4" rx="2" fill="var(--border)" fillOpacity="0.8" />
          <rect x="70" y="98" width="150" height="4" rx="2" fill="var(--border)" fillOpacity="0.65" />
        </g>

        {/* Back card 2 */}
        <g transform="rotate(4 185 135)">
          <rect
            x="56"
            y="38"
            width="246"
            height="182"
            rx="14"
            fill="var(--surface)"
            stroke="var(--border-strong)"
            strokeWidth="1.2"
            fillOpacity="0.72"
          />
          <circle cx="272" cy="60" r="4.5" fill="var(--secondary)" fillOpacity="0.45" />
          <rect x="78" y="64" width="110" height="5" rx="2.5" fill="var(--secondary)" fillOpacity="0.22" />
        </g>

        {/* Front index leaf */}
        <rect
          x="52"
          y="42"
          width="248"
          height="186"
          rx="14"
          fill="url(#hero-card-grad)"
          stroke="var(--border-strong)"
          strokeWidth="1.4"
        />
        {/* Double hairline top rule */}
        <line x1="72" y1="68" x2="280" y2="68" stroke="var(--accent)" strokeOpacity="0.55" strokeWidth="1.4" />
        <line x1="72" y1="72" x2="280" y2="72" stroke="var(--border)" strokeWidth="1" />
        {/* Catalog card punch holes */}
        <circle cx="276" cy="56" r="3" fill="var(--accent)" fillOpacity="0.85" />
        <circle cx="264" cy="56" r="3" fill="var(--secondary)" fillOpacity="0.85" />
        <circle cx="252" cy="56" r="3" fill="var(--amber)" fillOpacity="0.85" />
        {/* Abstract index header bar */}
        <rect x="72" y="52" width="76" height="7" rx="3.5" fill="var(--text)" fillOpacity="0.22" />

        {/* Abstract horizontal page rules + frequency hit markers (no prose) */}
        {[
          { y: 94, w: 122, marker: "accent", mw: 26 },
          { y: 112, w: 162, marker: null, mw: 0 },
          { y: 130, w: 94, marker: "secondary", mw: 44 },
          { y: 148, w: 146, marker: "amber", mw: 18 },
          { y: 166, w: 112, marker: null, mw: 0 },
          { y: 184, w: 72, marker: "accent", mw: 58 },
        ].map((row) => (
          <g key={row.y}>
            <rect x="72" y={row.y} width="12" height="5" rx="2.5" fill="var(--text-muted)" fillOpacity="0.32" />
            <rect x="92" y={row.y} width={row.w} height="5" rx="2.5" fill="var(--text)" fillOpacity="0.12" />
            {row.marker && (
              <rect
                x={280 - row.mw}
                y={row.y - 1.5}
                width={row.mw}
                height="8"
                rx="4"
                fill={
                  row.marker === "accent"
                    ? "var(--accent)"
                    : row.marker === "secondary"
                      ? "var(--secondary)"
                      : "var(--amber)"
                }
                fillOpacity="0.86"
              />
            )}
          </g>
        ))}

        {/* Mini book-edge barcode strip inside card footer */}
        <g transform="translate(72 203)">
          {Array.from({ length: 24 }).map((_, i) => {
            const h = [6, 9, 4, 12, 7, 14, 5, 10, 8, 16, 11, 5, 13, 6, 8, 15, 7, 4, 12, 9, 6, 11, 5, 8][i];
            const fill =
              h >= 14 ? "var(--accent)" : h >= 10 ? "var(--amber)" : "var(--border-strong)";
            return (
              <rect
                key={i}
                x={i * 8.7}
                y={16 - h}
                width="4.8"
                height={h}
                rx="1.2"
                fill={fill}
                fillOpacity={h >= 10 ? 0.9 : 0.65}
              />
            );
          })}
        </g>

        {/* Subtle animated scanline sweep clipped to front leaf */}
        <g clipPath="url(#hero-front-clip)">
          <rect
            className="hero-scanline"
            x="40"
            y="42"
            width="42"
            height="186"
            fill="url(#hero-scan-grad)"
          />
        </g>

        {/* Floating coordinate badge */}
        <g className="hero-badge" transform="translate(226 16)">
          <rect
            width="112"
            height="32"
            rx="16"
            fill="var(--accent)"
            stroke="var(--surface)"
            strokeWidth="2"
          />
          <circle cx="16" cy="16" r="4" fill="#F3D9B1" />
          <text
            x="28"
            y="20.5"
            fill="#FAF6F0"
            fontSize="12"
            fontWeight="700"
            fontFamily="var(--font-mono)"
          >
            p. 42 · ×6
          </text>
        </g>

        {/* Secondary floating token badge */}
        <g transform="translate(18 172)">
          <rect
            width="92"
            height="28"
            rx="14"
            fill="var(--surface)"
            stroke="var(--secondary)"
            strokeWidth="1.4"
          />
          <circle cx="14" cy="14" r="3.5" fill="var(--secondary)" />
          <text
            x="24"
            y="18"
            fill="var(--text)"
            fontSize="11"
            fontWeight="600"
            fontFamily="var(--font-mono)"
          >
            p. ii · ×2
          </text>
        </g>
      </svg>
    </div>
  );
}

/** Deterministic embossed geometric emblem for each cloth-bound book card. */
export function BookCoverGlyph({
  variant,
  color,
}: {
  variant: number;
  color: string;
}) {
  return (
    <svg viewBox="0 0 48 48" fill="none" className="cover-glyph" aria-hidden="true">
      {variant === 0 && (
        <>
          <circle cx="24" cy="24" r="16" stroke={color} strokeWidth="1.6" strokeOpacity="0.85" />
          <circle cx="24" cy="24" r="9" stroke={color} strokeWidth="1.2" strokeOpacity="0.6" />
          <line x1="8" y1="24" x2="40" y2="24" stroke={color} strokeWidth="1" strokeOpacity="0.45" />
          <circle cx="24" cy="24" r="2.6" fill={color} />
        </>
      )}
      {variant === 1 && (
        <>
          <rect x="10" y="10" width="28" height="28" rx="4" stroke={color} strokeWidth="1.6" strokeOpacity="0.85" />
          <line x1="19" y1="10" x2="19" y2="38" stroke={color} strokeWidth="1" strokeOpacity="0.45" />
          <line x1="29" y1="10" x2="29" y2="38" stroke={color} strokeWidth="1" strokeOpacity="0.45" />
          <line x1="10" y1="24" x2="38" y2="24" stroke={color} strokeWidth="1" strokeOpacity="0.45" />
          <rect x="20" y="15" width="8" height="8" rx="1" fill={color} fillOpacity="0.7" />
        </>
      )}
      {variant === 2 && (
        <>
          <polygon points="24,7 40,36 8,36" stroke={color} strokeWidth="1.6" strokeOpacity="0.85" />
          <polygon points="24,15 33,33 15,33" stroke={color} strokeWidth="1.1" strokeOpacity="0.55" />
          <circle cx="24" cy="27" r="2.5" fill={color} />
        </>
      )}
      {variant === 3 && (
        <>
          <circle cx="15" cy="31" r="3.5" stroke={color} strokeWidth="1.5" />
          <circle cx="24" cy="14" r="3.5" fill={color} fillOpacity="0.85" />
          <circle cx="34" cy="28" r="3.5" stroke={color} strokeWidth="1.5" />
          <line x1="17" y1="28" x2="22.5" y2="17" stroke={color} strokeWidth="1.4" strokeOpacity="0.75" />
          <line x1="26" y1="17" x2="32" y2="25" stroke={color} strokeWidth="1.4" strokeOpacity="0.75" />
          <line x1="18.5" y1="30.5" x2="30.5" y2="28.5" stroke={color} strokeWidth="1.2" strokeOpacity="0.5" />
        </>
      )}
      {variant === 4 && (
        <>
          <path d="M10 34 A16 16 0 0 1 38 34" stroke={color} strokeWidth="1.6" strokeOpacity="0.85" />
          <path d="M15 34 A11 11 0 0 1 33 34" stroke={color} strokeWidth="1.2" strokeOpacity="0.6" />
          <line x1="24" y1="12" x2="24" y2="34" stroke={color} strokeWidth="1.2" strokeOpacity="0.7" />
          <line x1="10" y1="34" x2="38" y2="34" stroke={color} strokeWidth="1.4" strokeOpacity="0.65" />
          <circle cx="24" cy="18" r="2.5" fill={color} />
        </>
      )}
    </svg>
  );
}

/** Minimalist stacked catalog cards with punch-hole motif (metadata-only fallback). */
export function MetadataCardArt() {
  return (
    <svg viewBox="0 0 120 88" fill="none" className="state-art" aria-hidden="true">
      <rect x="20" y="10" width="84" height="58" rx="7" fill="var(--surface-alt)" stroke="var(--border-strong)" strokeWidth="1.3" />
      <rect x="14" y="16" width="84" height="58" rx="7" fill="var(--surface)" stroke="var(--amber)" strokeWidth="1.4" />
      <line x1="26" y1="32" x2="86" y2="32" stroke="var(--amber)" strokeWidth="1.4" strokeOpacity="0.65" />
      <rect x="26" y="42" width="46" height="4.5" rx="2.2" fill="var(--border-strong)" fillOpacity="0.7" />
      <rect x="26" y="52" width="32" height="4.5" rx="2.2" fill="var(--border)" />
      <circle cx="56" cy="65" r="4.5" fill="var(--bg)" stroke="var(--border-strong)" strokeWidth="1.2" />
    </svg>
  );
}

/** Dashed book silhouette on a shelf with bookmark "+" symbol (unindexed ISBN). */
export function EmptyShelfArt() {
  return (
    <svg viewBox="0 0 120 88" fill="none" className="state-art" aria-hidden="true">
      <line x1="14" y1="74" x2="106" y2="74" stroke="var(--border-strong)" strokeWidth="2.4" strokeLinecap="round" />
      <rect x="22" y="24" width="16" height="50" rx="2.5" fill="var(--surface-alt)" stroke="var(--border-strong)" strokeWidth="1.2" />
      <rect x="41" y="18" width="14" height="56" rx="2.5" fill="var(--secondary)" fillOpacity="0.22" stroke="var(--secondary)" strokeWidth="1.2" strokeOpacity="0.65" />
      <rect x="59" y="20" width="24" height="54" rx="3" fill="var(--surface)" stroke="var(--accent)" strokeWidth="1.5" strokeDasharray="4 3" />
      <line x1="71" y1="40" x2="71" y2="54" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" />
      <line x1="64" y1="47" x2="78" y2="47" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" />
      <rect x="86" y="28" width="14" height="46" rx="2.5" fill="var(--surface-alt)" stroke="var(--border-strong)" strokeWidth="1.2" />
    </svg>
  );
}

/** Archival wax-style geometric seal representing commercial license restriction. */
export function RestrictedSealArt() {
  return (
    <svg viewBox="0 0 120 88" fill="none" className="state-art" aria-hidden="true">
      <circle cx="60" cy="44" r="31" fill="var(--accent-soft)" stroke="var(--accent)" strokeWidth="1.6" strokeDasharray="4 3" />
      <circle cx="60" cy="44" r="23" fill="var(--surface)" stroke="var(--accent)" strokeWidth="1.8" />
      <rect x="49" y="42" width="22" height="16" rx="3.5" stroke="var(--accent)" strokeWidth="2" />
      <path d="M53.5 42V37.5C53.5 33.9 56.4 31 60 31C63.6 31 66.5 33.9 66.5 37.5V42" stroke="var(--accent)" strokeWidth="2" strokeLinecap="round" />
      <circle cx="60" cy="50" r="2.2" fill="var(--accent)" />
    </svg>
  );
}

/** Stylized magnifying glass hovering over blank grid lines (zero-match search). */
export function NoMatchesArt() {
  return (
    <svg viewBox="0 0 120 84" fill="none" className="state-art" aria-hidden="true">
      <rect x="18" y="14" width="84" height="56" rx="8" fill="var(--surface-alt)" stroke="var(--border)" strokeWidth="1.2" />
      <line x1="30" y1="28" x2="78" y2="28" stroke="var(--border-strong)" strokeWidth="3" strokeLinecap="round" strokeOpacity="0.6" />
      <line x1="30" y1="40" x2="64" y2="40" stroke="var(--border-strong)" strokeWidth="3" strokeLinecap="round" strokeOpacity="0.45" />
      <line x1="30" y1="52" x2="72" y2="52" stroke="var(--border-strong)" strokeWidth="3" strokeLinecap="round" strokeOpacity="0.45" />
      <circle cx="72" cy="44" r="15" fill="var(--surface)" stroke="var(--secondary)" strokeWidth="2.4" />
      <line x1="83" y1="55" x2="96" y2="68" stroke="var(--secondary)" strokeWidth="3.5" strokeLinecap="round" />
      <line x1="65" y1="44" x2="79" y2="44" stroke="var(--text-muted)" strokeWidth="1.8" strokeLinecap="round" strokeOpacity="0.6" />
    </svg>
  );
}

/* Crisp 16–18px UI micro-icons */

export function SealIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M8 1.6L13 3.6V7.8C13 11 10.9 13.5 8 14.5C5.1 13.5 3 11 3 7.8V3.6L8 1.6Z" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
      <path d="M5.7 8.1L7.3 9.7L10.6 6.3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function SunIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="4.2" stroke="currentColor" strokeWidth="1.9" />
      <path d="M12 2.5V5M12 19V21.5M4.9 4.9L6.7 6.7M17.3 17.3L19.1 19.1M2.5 12H5M19 12H21.5M4.9 19.1L6.7 17.3M17.3 6.7L19.1 4.9" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
    </svg>
  );
}

export function MoonIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path d="M20.5 14.5A8.5 8.5 0 0 1 9.5 3.5a8.5 8.5 0 1 0 11 11Z" stroke="currentColor" strokeWidth="1.9" strokeLinejoin="round" />
    </svg>
  );
}

export function ViewfinderIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <path d="M3 7V4.5C3 3.67 3.67 3 4.5 3H7M13 3H15.5C16.33 3 17 3.67 17 4.5V7M17 13V15.5C17 16.33 16.33 17 15.5 17H13M7 17H4.5C3.67 17 3 16.33 3 15.5V13" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <line x1="6" y1="10" x2="14" y2="10" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export function SearchIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <circle cx="9" cy="9" r="5.5" stroke="currentColor" strokeWidth="1.8" />
      <line x1="13.2" y1="13.2" x2="17" y2="17" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export function CheckCircleIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <circle cx="10" cy="10" r="8" stroke="currentColor" strokeWidth="1.7" />
      <path d="M6.6 10.2L8.9 12.5L13.6 7.7" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function AlertCircleIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <circle cx="10" cy="10" r="8" stroke="currentColor" strokeWidth="1.7" />
      <line x1="10" y1="6.2" x2="10" y2="10.8" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      <circle cx="10" cy="13.7" r="1" fill="currentColor" />
    </svg>
  );
}

export function ArrowRightIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M3 8H13M9 4L13 8L9 12" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function ArrowLeftIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M13 8H3M7 4L3 8L7 12" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function CloseIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 20 20" fill="none" aria-hidden="true">
      <path d="M5 5L15 15M15 5L5 15" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" />
    </svg>
  );
}
