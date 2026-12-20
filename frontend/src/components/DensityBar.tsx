import { useMemo, useState } from "react";
import type { PageHit } from "../lib/search";
import type { Chapter } from "../types";

interface DensityBarProps {
  totalPages: number;
  pageLabels: string[];
  hits: PageHit[];
  highlightedPageIdx: number | null;
  onSelectPage: (pageIdx: number) => void;
  chapters?: Chapter[];
  animationKey?: string;
}

const MAX_BINS = 120;
const NUMERIC_LABEL_RE = /^\d+$/;

interface Bin {
  startIdx: number;
  endIdx: number;
  labelRange: string;
  count: number;
  targetPageIdx: number | null;
}

function buildBins(
  totalPages: number,
  pageLabels: string[],
  hits: PageHit[],
): Bin[] {
  if (totalPages <= 0) {
    return [];
  }
  const hitByPage = new Map<number, number>();
  for (const hit of hits) {
    hitByPage.set(hit.pageIdx, hit.count);
  }

  const binCount = Math.min(totalPages, MAX_BINS);
  const bins: Bin[] = [];

  for (let b = 0; b < binCount; b += 1) {
    const startIdx = Math.floor((b * totalPages) / binCount);
    const endIdx = Math.max(
      startIdx,
      Math.floor(((b + 1) * totalPages) / binCount) - 1,
    );
    let count = 0;
    let bestPageIdx: number | null = null;
    let bestPageCount = 0;
    for (let p = startIdx; p <= endIdx; p += 1) {
      const c = hitByPage.get(p) ?? 0;
      count += c;
      if (c > bestPageCount) {
        bestPageCount = c;
        bestPageIdx = p;
      }
    }
    const startLabel = pageLabels[startIdx] ?? String(startIdx + 1);
    const endLabel = pageLabels[endIdx] ?? String(endIdx + 1);
    const labelRange = startIdx === endIdx ? `p. ${startLabel}` : `pp. ${startLabel}–${endLabel}`;
    bins.push({
      startIdx,
      endIdx,
      labelRange,
      count,
      targetPageIdx: bestPageIdx,
    });
  }

  return bins;
}

export function DensityBar({
  totalPages,
  pageLabels,
  hits,
  highlightedPageIdx,
  onSelectPage,
  chapters = [],
  animationKey = "",
}: DensityBarProps) {
  const [activeReadout, setActiveReadout] = useState<string | null>(null);

  const bins = useMemo(
    () => buildBins(totalPages, pageLabels, hits),
    [totalPages, pageLabels, hits],
  );

  const chapterMarkers = useMemo(() => {
    if (chapters.length === 0 || totalPages <= 0) {
      return [];
    }
    const marks: number[] = [];
    const sorted = [...chapters].sort((a, b) => a.order_idx - b.order_idx);
    for (const ch of sorted) {
      const idx = pageLabels.findIndex(
        (lbl) => NUMERIC_LABEL_RE.test(lbl.trim()) && Number.parseInt(lbl.trim(), 10) === ch.start_page,
      );
      if (idx > 0 && idx < totalPages) {
        marks.push(idx / totalPages);
      }
    }
    return marks;
  }, [chapters, pageLabels, totalPages]);

  if (bins.length === 0) {
    return null;
  }

  const maxCount = Math.max(1, ...bins.map((b) => b.count));
  const peakBinIdx = bins.findIndex((b) => b.count > 0 && b.count === maxCount);

  const width = 640;
  const topPad = 14;
  const barAreaH = 54;
  const rulerY = topPad + barAreaH + 2;
  const svgH = rulerY + 6;
  const binWidth = width / bins.length;
  const gap = bins.length > 70 ? 0.7 : 1.8;

  const firstLabel = pageLabels[0] ?? "1";
  const q1Label = pageLabels[Math.floor((totalPages - 1) * 0.25)] ?? firstLabel;
  const midLabel = pageLabels[Math.floor((totalPages - 1) * 0.5)] ?? firstLabel;
  const q3Label = pageLabels[Math.floor((totalPages - 1) * 0.75)] ?? firstLabel;
  const lastLabel = pageLabels[totalPages - 1] ?? String(totalPages);

  return (
    <div className="density-wrap">
      <div className="density-header">
        <span>Page-edge distribution · {totalPages} pages</span>
        <span className="density-readout" aria-live="polite">
          {activeReadout ?? "Hover or tap a highlighted bar"}
        </span>
      </div>

      <div className="density-frame">
        <svg
          key={animationKey}
          className="density-svg"
          viewBox={`0 0 ${width} ${svgH}`}
          preserveAspectRatio="none"
          role="img"
          aria-label={`Hit density across ${totalPages} pages`}
          onMouseLeave={() => setActiveReadout(null)}
        >
          {/* Baseline ruler */}
          <line
            x1="0"
            y1={rulerY}
            x2={width}
            y2={rulerY}
            stroke="var(--border-strong)"
            strokeWidth="1"
          />

          {/* Faint chapter boundary hairlines */}
          {chapterMarkers.map((frac, i) => {
            const x = frac * width;
            return (
              <line
                key={`ch-${i}`}
                x1={x}
                y1={topPad - 2}
                x2={x}
                y2={rulerY}
                stroke="var(--secondary)"
                strokeOpacity="0.32"
                strokeWidth="1"
                strokeDasharray="2 2"
              />
            );
          })}

          {/* Bars */}
          {bins.map((bin, idx) => {
            const x = idx * binWidth + gap / 2;
            const barW = Math.max(1.2, binWidth - gap);
            const ratio = bin.count > 0 ? bin.count / maxCount : 0;
            const barH = bin.count > 0 ? Math.max(7, ratio * barAreaH) : 3;
            const y = rulerY - barH;
            const isHighlighted =
              highlightedPageIdx !== null &&
              highlightedPageIdx >= bin.startIdx &&
              highlightedPageIdx <= bin.endIdx;

            const fill =
              bin.count === 0
                ? "var(--bar-empty)"
                : isHighlighted
                  ? "var(--secondary)"
                  : ratio > 0.66
                    ? "var(--bar-high)"
                    : ratio > 0.33
                      ? "var(--bar-mid)"
                      : "var(--bar-low)";

            const label =
              bin.count === 0
                ? `${bin.labelRange} · no hits`
                : `${bin.labelRange} · ×${bin.count}`;

            const activate = () => {
              if (bin.targetPageIdx !== null) {
                onSelectPage(bin.targetPageIdx);
                setActiveReadout(label);
              }
            };

            return (
              <rect
                key={`${bin.startIdx}-${bin.endIdx}`}
                className={bin.count > 0 ? "density-bar" : undefined}
                style={
                  bin.count > 0
                    ? { animationDelay: `${Math.min(idx * 4, 180)}ms` }
                    : undefined
                }
                x={x}
                y={y}
                width={barW}
                height={barH}
                rx={Math.min(2, barW / 2)}
                fill={fill}
                tabIndex={bin.count > 0 ? 0 : -1}
                role={bin.count > 0 ? "button" : undefined}
                aria-label={label}
                onMouseEnter={() => setActiveReadout(label)}
                onFocus={() => setActiveReadout(label)}
                onBlur={() => setActiveReadout(null)}
                onClick={activate}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    activate();
                  }
                }}
              >
                <title>{label}</title>
              </rect>
            );
          })}

          {/* Bookmark triangle marker above the peak bar */}
          {peakBinIdx >= 0 && (() => {
            const cx = peakBinIdx * binWidth + binWidth / 2;
            return (
              <polygon
                points={`${cx - 5},2 ${cx + 5},2 ${cx},10`}
                fill="var(--accent)"
              >
                <title>{`Peak: ${bins[peakBinIdx].labelRange} · ×${bins[peakBinIdx].count}`}</title>
              </polygon>
            );
          })()}
        </svg>
      </div>

      <div className="density-footer">
        <div className="density-ticks">
          <span>p. {firstLabel}</span>
          {totalPages >= 8 && <span>p. {q1Label}</span>}
          {totalPages >= 4 && <span>p. {midLabel}</span>}
          {totalPages >= 8 && <span>p. {q3Label}</span>}
          <span>p. {lastLabel}</span>
        </div>
        <div className="intensity-legend" aria-hidden="true">
          <span>Low</span>
          <span className="legend-swatch" style={{ background: "var(--bar-low)" }} />
          <span className="legend-swatch" style={{ background: "var(--bar-mid)" }} />
          <span className="legend-swatch" style={{ background: "var(--bar-high)" }} />
          <span>Peak</span>
        </div>
      </div>
    </div>
  );
}
