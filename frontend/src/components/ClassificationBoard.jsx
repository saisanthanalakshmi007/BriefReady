import { AlertCircle, CheckCircle2, HelpCircle } from "lucide-react";

function ColumnCard({ title, count, badgeText, headerClass, borderClass, icon: Icon, emptyText, children }) {
  return (
    <div className={`flex flex-col rounded-xl border ${borderClass} bg-white shadow-sm`}>
      <div className={`flex items-center justify-between gap-2 rounded-t-xl px-4 py-3 ${headerClass}`}>
        <div className="flex items-center gap-2">
          <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
          <h3 className="text-sm font-bold tracking-wide uppercase">{title}</h3>
        </div>
        <span className="rounded-full bg-white/90 px-2.5 py-0.5 text-xs font-bold text-slate-900">
          {count} · {badgeText}
        </span>
      </div>

      <div className="flex-1 p-4">
        {count === 0 ? (
          <p className="text-sm text-slate-500">{emptyText}</p>
        ) : (
          <ul className="space-y-3">{children}</ul>
        )}
      </div>
    </div>
  );
}

export default function ClassificationBoard({ confirmed = [], unclear = [], missing = [] }) {
  return (
    <section aria-labelledby="classification-heading">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="classification-heading" className="text-lg font-semibold text-slate-900">
          3. Requirement Classification
        </h2>
        <p className="text-xs text-slate-600">
          Every Confirmed and Unclear item cites an exact quote; Missing items come from the project-type checklist.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* CONFIRMED */}
        <ColumnCard
          title="Confirmed"
          count={confirmed.length}
          badgeText="Verified"
          headerClass="bg-teal-700 text-white"
          borderClass="border-teal-200"
          icon={CheckCircle2}
          emptyText="No confirmed items could be verified from this request yet."
        >
          {confirmed.map((item) => (
            <li
              key={item.id}
              className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-sm"
            >
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="rounded-sm bg-teal-100 px-2 py-0.5 text-xs font-semibold text-teal-900">
                  Confirmed
                </span>
                {item.is_exclusion && (
                  <span className="rounded-sm bg-rose-100 px-2 py-0.5 text-xs font-semibold text-rose-900">
                    Explicit Exclusion
                  </span>
                )}
                {item.evidence_source === "reply" && (
                  <span className="rounded-sm bg-sky-100 px-2 py-0.5 text-xs font-semibold text-sky-900">
                    From client reply
                  </span>
                )}
              </div>
              <p className="mt-1.5 font-medium text-slate-900">{item.summary}</p>
              {item.quote && (
                <p className="mt-1.5 rounded-sm border-l-2 border-teal-600 bg-white px-2.5 py-1 text-xs text-slate-700">
                  Quote: &ldquo;{item.quote}&rdquo;
                </p>
              )}
              {item.related_question && (
                <p className="mt-1 text-xs text-sky-800">
                  Resolved question: {item.related_question}
                </p>
              )}
            </li>
          ))}
        </ColumnCard>

        {/* UNCLEAR */}
        <ColumnCard
          title="Unclear"
          count={unclear.length}
          badgeText="Needs clarity"
          headerClass="bg-amber-600 text-white"
          borderClass="border-amber-200"
          icon={AlertCircle}
          emptyText="No vague or conflicting wording detected."
        >
          {unclear.map((item) => (
            <li
              key={item.id}
              className="rounded-lg border border-amber-200 bg-amber-50/40 p-3 text-sm"
            >
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="rounded-sm bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-950">
                  Unclear
                </span>
                {item.vague_terms?.map((term) => (
                  <span
                    key={term}
                    className="rounded-sm border border-amber-300 bg-white px-2 py-0.5 text-xs font-medium text-amber-900"
                  >
                    Vague: &ldquo;{term}&rdquo;
                  </span>
                ))}
              </div>
              <p className="mt-1.5 font-medium text-slate-900">{item.summary}</p>
              {item.quote && (
                <p className="mt-1.5 rounded-sm border-l-2 border-amber-500 bg-white px-2.5 py-1 text-xs text-slate-700">
                  Quote: &ldquo;{item.quote}&rdquo;
                </p>
              )}
              <p className="mt-1.5 text-xs text-slate-700">{item.reason}</p>
            </li>
          ))}
        </ColumnCard>

        {/* MISSING */}
        <ColumnCard
          title="Missing"
          count={missing.length}
          badgeText="Not stated"
          headerClass="bg-rose-700 text-white"
          borderClass="border-rose-200"
          icon={HelpCircle}
          emptyText="All checklist decisions are accounted for."
        >
          {missing.map((item) => (
            <li
              key={item.id}
              className="rounded-lg border border-rose-200 bg-rose-50/40 p-3 text-sm"
            >
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="rounded-sm bg-rose-100 px-2 py-0.5 text-xs font-semibold text-rose-950">
                  Missing
                </span>
                {item.checklist_key && (
                  <span className="rounded-sm bg-white px-2 py-0.5 text-xs font-medium text-slate-700 ring-1 ring-slate-200">
                    Checklist: {item.checklist_key.replaceAll("_", " ")}
                  </span>
                )}
              </div>
              <p className="mt-1.5 font-medium text-slate-900">{item.summary}</p>
              <p className="mt-1 text-xs text-slate-600">
                No phrase in the request settles this decision.
              </p>
            </li>
          ))}
        </ColumnCard>
      </div>
    </section>
  );
}
