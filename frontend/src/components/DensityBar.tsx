import type { PageHit } from "../lib/search";

interface DensityBarProps {
  totalPages: number;
  pageLabels: string[];
  hits: PageHit[];
  highlightedPageIdx: number | null;
  onSelectPage: (pageIdx: number) => void;
}

const MAX_BINS = 120;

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
}: DensityBarProps) {
  const bins = buildBins(totalPages, pageLabels, hits);
  if (bins.length === 0) {
    return null;
  }

  const maxCount = Math.max(1, ...bins.map((b) => b.count));
  const width = 600;
  const height = 52;
  const binWidth = width / bins.length;
  const gap = bins.length > 60 ? 0.6 : 1.5;

  const firstLabel = pageLabels[0] ?? "1";
  const lastLabel = pageLabels[totalPages - 1] ?? String(totalPages);

  return (
    <div className="density-wrap">
      <div className="density-header">
        <span>Term distribution across {totalPages} pages</span>
        <span className="hint-muted">Tap a highlighted bar to jump</span>
      </div>
      <svg
        className="density-svg"
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="none"
        role="img"
        aria-label={`Hit density across ${totalPages} pages`}
      >
        {bins.map((bin, idx) => {
          const x = idx * binWidth + gap / 2;
          const barW = Math.max(1, binWidth - gap);
          const ratio = bin.count > 0 ? bin.count / maxCount : 0;
          const barH = bin.count > 0 ? Math.max(6, ratio * (height - 8)) : 3;
          const y = height - barH - 2;
          const isHighlighted =
            highlightedPageIdx !== null &&
            highlightedPageIdx >= bin.startIdx &&
            highlightedPageIdx <= bin.endIdx;
          const fill =
            bin.count === 0
              ? "#d8d0c0"
              : isHighlighted
                ? "#1e3a2f"
                : ratio > 0.66
                  ? "#a16414"
                  : ratio > 0.33
                    ? "#c08024"
                    : "#d8a454";
          const label =
            bin.count === 0
              ? `${bin.labelRange}: no hits`
              : `${bin.labelRange}: ${bin.count} ${bin.count === 1 ? "hit" : "hits"}`;

          const activate = () => {
            if (bin.targetPageIdx !== null) {
              onSelectPage(bin.targetPageIdx);
            }
          };

          return (
            <rect
              key={`${bin.startIdx}-${bin.endIdx}`}
              className={bin.count > 0 ? "density-bar" : undefined}
              x={x}
              y={y}
              width={barW}
              height={barH}
              rx={1.5}
              fill={fill}
              tabIndex={bin.count > 0 ? 0 : -1}
              role={bin.count > 0 ? "button" : undefined}
              aria-label={label}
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
      </svg>
      <div className="density-legend">
        <span>p. {firstLabel}</span>
        <span>p. {lastLabel}</span>
      </div>
    </div>
  );
}
