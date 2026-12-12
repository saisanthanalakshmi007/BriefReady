import { useState } from "react";
import { Check, ClipboardList, Copy, FileEdit } from "lucide-react";
import { copyToClipboard } from "../utils/clipboard";

export default function BriefAndChecklist({
  briefFields,
  onBriefFieldChange,
  deliverables,
  onToggleDeliverable,
  onDeliverableLabelChange,
  isDemoMode = false,
}) {
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);

  async function handleCopyBrief() {
    const briefLines = briefFields.map((f) => `${f.label}: ${f.value}`);
    const checklistLines =
      deliverables.length > 0
        ? deliverables.map((d) => `${d.checked ? "[x]" : "[ ]"} ${d.label} (evidence: "${d.quote}")`)
        : ["No confirmed deliverables yet — clarify scope with the client first."];

    const header = isDemoMode
      ? ["[DEMO MODE – SAMPLE DATA]", "PROJECT BRIEF (SAMPLE DRAFT)"]
      : ["PROJECT BRIEF (DRAFT)"];

    const formatted = [
      ...header,
      "=====================",
      ...briefLines,
      "",
      "DELIVERABLES CHECKLIST",
      "======================",
      ...checklistLines,
    ].join("\n");

    const ok = await copyToClipboard(formatted);
    if (ok) {
      setCopyError(false);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } else {
      setCopyError(true);
    }
  }

  return (
    <section
      aria-labelledby="brief-heading"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-2">
          <FileEdit className="h-5 w-5 text-teal-700" aria-hidden="true" />
          <div>
            <h2 id="brief-heading" className="text-lg font-semibold text-slate-900">
              4. Editable Draft Brief &amp; Deliverables Checklist
            </h2>
            <p className="text-xs text-slate-600">
              Generated strictly from verified Confirmed details. Unresolved items say &ldquo;To be confirmed&rdquo;. Edit any field before sharing.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleCopyBrief}
          className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
        >
          {copied ? (
            <>
              <Check className="h-4 w-4 text-teal-400" aria-hidden="true" />
              <span>Copied Brief &amp; Checklist</span>
            </>
          ) : (
            <>
              <Copy className="h-4 w-4" aria-hidden="true" />
              <span>Copy Brief &amp; Checklist</span>
            </>
          )}
        </button>
      </div>

      <div className="sr-only" role="status" aria-live="polite">
        {copied ? "Brief and deliverables checklist copied to clipboard." : ""}
      </div>

      {copyError && (
        <p role="alert" className="mt-3 text-xs font-medium text-rose-700">
          Your browser blocked automatic clipboard access. You can select and copy the brief fields manually.
        </p>
      )}

      <div className="mt-5 grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Editable Brief Fields */}
        <div className="space-y-4 lg:col-span-7">
          {briefFields.map((field) => {
            const inputId = `brief-field-${field.key}`;
            const isTbc = field.value.trim().toLowerCase() === "to be confirmed";
            return (
              <div key={field.key}>
                <div className="flex items-center justify-between gap-2">
                  <label
                    htmlFor={inputId}
                    className="text-sm font-semibold text-slate-800"
                  >
                    {field.label}
                  </label>
                  <span
                    className={`rounded-sm px-2 py-0.5 text-xs font-semibold ${
                      isTbc
                        ? "bg-slate-100 text-slate-700"
                        : "bg-teal-50 text-teal-800 ring-1 ring-teal-200"
                    }`}
                  >
                    {isTbc ? "To be confirmed" : "Verified"}
                  </span>
                </div>
                <textarea
                  id={inputId}
                  name={field.key}
                  rows={field.value.length > 90 ? 3 : 2}
                  value={field.value}
                  onChange={(e) => onBriefFieldChange(field.key, e.target.value)}
                  className={`mt-1.5 block w-full rounded-lg border px-3 py-2 text-sm text-slate-900 shadow-xs focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600 ${
                    isTbc
                      ? "border-slate-300 bg-slate-50 text-slate-700"
                      : "border-teal-300 bg-white"
                  }`}
                />
              </div>
            );
          })}
        </div>

        {/* Deliverables Checklist */}
        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 lg:col-span-5">
          <div className="flex items-center gap-2 border-b border-slate-200 pb-3">
            <ClipboardList className="h-5 w-5 text-teal-700" aria-hidden="true" />
            <h3 className="text-base font-semibold text-slate-900">
              Deliverables Checklist ({deliverables.length})
            </h3>
          </div>
          <p className="mt-2 text-xs text-slate-600">
            Includes only verified, non-excluded deliverables and features.
          </p>

          {deliverables.length === 0 ? (
            <div className="mt-4 rounded-lg border border-dashed border-slate-300 bg-white p-4 text-sm text-slate-600">
              No confirmed positive deliverables yet. Use the client questions to clarify scope first.
            </div>
          ) : (
            <div className="mt-4 space-y-3">
              {deliverables.map((item) => {
                const checkId = `deliv-check-${item.id}`;
                return (
                  <div
                    key={item.id}
                    className="rounded-lg border border-slate-200 bg-white p-3"
                  >
                    <div className="flex items-start gap-3">
                      <input
                        id={checkId}
                        type="checkbox"
                        checked={item.checked}
                        onChange={() => onToggleDeliverable(item.id)}
                        className="mt-1 h-4 w-4 shrink-0 accent-teal-700"
                      />
                      <div className="min-w-0 flex-1">
                        <label
                          htmlFor={checkId}
                          className="sr-only"
                        >
                          Toggle deliverable {item.label}
                        </label>
                        <input
                          type="text"
                          value={item.label}
                          aria-label={`Edit deliverable: ${item.label}`}
                          onChange={(e) =>
                            onDeliverableLabelChange(item.id, e.target.value)
                          }
                          className="w-full rounded-sm border border-transparent px-1 py-0.5 text-sm font-medium text-slate-900 hover:border-slate-200 focus:border-teal-600 focus:outline-none"
                        />
                        <p className="mt-1 px-1 text-xs text-slate-500">
                          Evidence ({item.evidence_source === "reply" ? "from reply" : "from request"}): &ldquo;{item.quote}&rdquo;
                        </p>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
