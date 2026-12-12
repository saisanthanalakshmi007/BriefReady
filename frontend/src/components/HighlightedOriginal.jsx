import { FileText } from "lucide-react";

const HIGHLIGHT_STYLES = {
  Confirmed: "bg-teal-100 text-teal-950 border-b-2 border-teal-600",
  Unclear: "bg-amber-100 text-amber-950 border-b-2 border-amber-500",
  Contradiction: "bg-rose-100 text-rose-950 border-b-2 border-rose-600",
};

function renderHighlightedSegments(text, highlights = []) {
  if (!text || highlights.length === 0) {
    return <span>{text}</span>;
  }

  const sorted = [...highlights]
    .filter((h) => h.start >= 0 && h.end <= text.length && h.start < h.end)
    .sort((a, b) => a.start - b.start);

  const segments = [];
  let cursor = 0;

  for (let i = 0; i < sorted.length; i += 1) {
    const h = sorted[i];
    if (h.start < cursor) continue;
    if (h.start > cursor) {
      segments.push(
        <span key={`plain-${cursor}`}>{text.slice(cursor, h.start)}</span>
      );
    }
    const cls = HIGHLIGHT_STYLES[h.status] || "bg-slate-200 text-slate-900";
    segments.push(
      <mark
        key={`hl-${h.start}-${h.end}`}
        className={`rounded-xs px-1 py-0.5 font-medium ${cls}`}
        title={`${h.status}: ${h.label}`}
      >
        {text.slice(h.start, h.end)}
      </mark>
    );
    cursor = h.end;
  }

  if (cursor < text.length) {
    segments.push(<span key={`plain-end`}>{text.slice(cursor)}</span>);
  }

  return segments;
}

export default function HighlightedOriginal({ originalRequest, highlights, isDemoMode = false }) {
  return (
    <section
      aria-labelledby="original-request-heading"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <FileText className="h-5 w-5 text-slate-700" aria-hidden="true" />
          <h2
            id="original-request-heading"
            className="text-lg font-semibold text-slate-900"
          >
            {isDemoMode
              ? "2. Sample Request Shown (Demo Mode)"
              : "2. Original Request (Preserved Verbatim)"}
          </h2>
          {isDemoMode && (
            <span className="rounded-sm bg-amber-100 px-2 py-0.5 text-xs font-bold text-amber-950 ring-1 ring-amber-300">
              Sample Text Only
            </span>
          )}
        </div>

        {/* Non-color-only legend */}
        <div className="flex flex-wrap items-center gap-2 text-xs font-medium">
          <span className="inline-flex items-center gap-1 rounded-md border border-teal-300 bg-teal-50 px-2 py-0.5 text-teal-900">
            Confirmed quote
          </span>
          <span className="inline-flex items-center gap-1 rounded-md border border-amber-300 bg-amber-50 px-2 py-0.5 text-amber-900">
            Unclear / vague
          </span>
          <span className="inline-flex items-center gap-1 rounded-md border border-rose-300 bg-rose-50 px-2 py-0.5 text-rose-900">
            Contradiction
          </span>
        </div>
      </div>

      <p className="mt-1 text-xs text-slate-600">
        {isDemoMode
          ? "This is the precomputed sample request shown for demonstration — your own pasted text in Section 1 was not analyzed."
          : "Shown unchanged throughout your session so every point can be checked against the client's exact words."}
      </p>

      <blockquote className="mt-3 whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-900 sm:text-base">
        {renderHighlightedSegments(originalRequest, highlights)}
      </blockquote>
    </section>
  );
}
