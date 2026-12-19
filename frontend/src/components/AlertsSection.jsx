import { AlertTriangle, GitBranch, History, ShieldCheck } from "lucide-react";

export default function AlertsSection({
  contradictions = [],
  needsReview = [],
  revised = [],
  phased = [],
}) {
  if (
    contradictions.length === 0 &&
    needsReview.length === 0 &&
    revised.length === 0 &&
    phased.length === 0
  ) {
    return null;
  }

  return (
    <section aria-label="Guardrail and contradiction alerts" className="space-y-4">
      {contradictions.length > 0 && (
        <div className="rounded-xl border border-rose-300 bg-rose-50 p-5 shadow-sm">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-5 w-5 shrink-0 text-rose-700" aria-hidden="true" />
            <h2 className="text-base font-semibold text-rose-950">
              Contradiction Flags ({contradictions.length})
            </h2>
          </div>
          <p className="mt-1 text-sm text-rose-900">
            Conflicting statements were found. Contradictory items are blocked from being marked Confirmed until the client clarifies.
          </p>

          <ul className="mt-4 space-y-3">
            {contradictions.map((flag) => (
              <li
                key={flag.id}
                className="rounded-lg border border-rose-200 bg-white p-4 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">
                    {flag.topic}
                  </span>
                  <span
                    className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      flag.resolved
                        ? "bg-teal-100 text-teal-900"
                        : "bg-rose-100 text-rose-900"
                    }`}
                  >
                    {flag.resolved ? "Resolved via reply" : "Unresolved conflict"}
                  </span>
                </div>
                <p className="mt-1.5 text-slate-700">{flag.explanation}</p>
                <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800">
                    <span className="font-semibold text-slate-600">Statement A: </span>
                    &ldquo;{flag.quote_a}&rdquo;
                  </div>
                  <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800">
                    <span className="font-semibold text-slate-600">Statement B: </span>
                    &ldquo;{flag.quote_b}&rdquo;
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {needsReview.length > 0 && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-5 shadow-sm">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 shrink-0 text-amber-800" aria-hidden="true" />
            <h2 className="text-base font-semibold text-amber-950">
              Needs Review — Unverified AI Proposals ({needsReview.length})
            </h2>
          </div>
          <p className="mt-1 text-sm text-amber-900">
            These items were proposed during extraction, but their quotes could not be verified word-for-word in the source text. They are excluded from the Confirmed brief and Deliverables checklist.
          </p>

          <ul className="mt-3 space-y-2">
            {needsReview.map((item) => (
              <li
                key={item.id}
                className="rounded-lg border border-amber-200 bg-white px-4 py-3 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">{item.summary}</span>
                  <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-900">
                    Needs Review
                  </span>
                </div>
                {item.quote && (
                  <p className="mt-1 text-xs text-slate-600">
                    Proposed quote (not matched): &ldquo;{item.quote}&rdquo;
                  </p>
                )}
                <p className="mt-1 text-xs text-slate-700">{item.reason}</p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {revised.length > 0 && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-5 shadow-sm">
          <div className="flex items-center gap-2">
            <History className="h-5 w-5 shrink-0 text-indigo-700" aria-hidden="true" />
            <h2 className="text-base font-semibold text-indigo-950">
              Revised Requirements ({revised.length})
            </h2>
          </div>
          <p className="mt-1 text-sm text-indigo-900">
            Earlier statements explicitly replaced by newer requirements. Original wording is preserved for auditability.
          </p>
          <ul className="mt-3 space-y-2">
            {revised.map((item) => (
              <li key={item.id} className="rounded-lg border border-indigo-200 bg-white px-4 py-3 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">{item.summary}</span>
                  <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-900">
                    Revised
                  </span>
                </div>
                {(item.previous_quote || item.quote) && (
                  <p className="mt-1 text-xs text-slate-600">
                    Previous quote: &ldquo;{item.previous_quote || item.quote}&rdquo;
                  </p>
                )}
                <p className="mt-1 text-xs text-slate-700">{item.reason}</p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {phased.length > 0 && (
        <div className="rounded-xl border border-sky-200 bg-sky-50/70 p-5 shadow-sm">
          <div className="flex items-center gap-2">
            <GitBranch className="h-5 w-5 shrink-0 text-sky-700" aria-hidden="true" />
            <h2 className="text-base font-semibold text-sky-950">
              Phased Delivery Scope ({phased.length})
            </h2>
          </div>
          <p className="mt-1 text-sm text-sky-900">
            Requirements intentionally sequenced across delivery phases rather than conflicting in the same milestone.
          </p>
          <ul className="mt-3 space-y-2">
            {phased.map((item) => (
              <li key={item.id} className="rounded-lg border border-sky-200 bg-white px-4 py-3 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-slate-900">{item.summary}</span>
                  <span className="rounded-full bg-sky-100 px-2.5 py-0.5 text-xs font-semibold text-sky-900">
                    {item.phase_label || "Phased"}
                  </span>
                </div>
                {item.quote && (
                  <p className="mt-1 text-xs text-slate-600">
                    Quote: &ldquo;{item.quote}&rdquo;
                  </p>
                )}
                <p className="mt-1 text-xs text-slate-700">{item.reason}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
