import { useState } from "react";
import { Check, Copy, MessageSquareQuote } from "lucide-react";
import { copyToClipboard } from "../utils/clipboard";

const PRIORITY_BADGES = {
  Scope: "bg-rose-100 text-rose-900 border-rose-200",
  "Time and Cost": "bg-amber-100 text-amber-900 border-amber-200",
  "Style and Polish": "bg-sky-100 text-sky-900 border-sky-200",
};

export default function ClientQuestions({
  questions = [],
  onQuestionChange,
  isDemoMode = false,
}) {
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);

  async function handleCopyQuestions() {
    if (questions.length === 0) return;
    const prefix = isDemoMode ? ["[DEMO MODE – SAMPLE DATA]", ""] : [];
    const lines = [
      ...prefix,
      "Hi! Before I prepare your final brief and quote, could you confirm a few details?",
      "",
      ...questions.map((q, idx) => `${idx + 1}. ${q.question}`),
    ];

    const ok = await copyToClipboard(lines.join("\n"));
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
      aria-labelledby="questions-heading"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-2">
          <MessageSquareQuote className="h-5 w-5 text-teal-700" aria-hidden="true" />
          <div>
            <h2 id="questions-heading" className="text-lg font-semibold text-slate-900">
              5. Prioritised Client Questions ({questions.length})
            </h2>
            <p className="text-xs text-slate-600">
              Ranked by impact: <strong>1. Scope</strong> → <strong>2. Time and Cost</strong> → <strong>3. Style and Polish</strong>. Edit wording before copying.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={handleCopyQuestions}
          disabled={questions.length === 0}
          className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
        >
          {copied ? (
            <>
              <Check className="h-4 w-4" aria-hidden="true" />
              <span>Copied Client Questions</span>
            </>
          ) : (
            <>
              <Copy className="h-4 w-4" aria-hidden="true" />
              <span>Copy Client Questions</span>
            </>
          )}
        </button>
      </div>

      <div className="sr-only" role="status" aria-live="polite">
        {copied ? "Client questions copied to clipboard." : ""}
      </div>

      {copyError && (
        <p role="alert" className="mt-3 text-xs font-medium text-rose-700">
          Your browser blocked automatic clipboard access. Please copy the questions manually from the list below.
        </p>
      )}

      {questions.length === 0 ? (
        <p className="mt-4 text-sm text-slate-600">
          No open questions remain — all checklist decisions have been answered!
        </p>
      ) : (
        <ol className="mt-4 space-y-3">
          {questions.map((q, index) => {
            const badgeClass =
              PRIORITY_BADGES[q.priority] || "bg-slate-100 text-slate-900 border-slate-200";
            return (
              <li
                key={q.id}
                className="rounded-lg border border-slate-200 bg-slate-50/70 p-4"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-slate-900 text-xs font-bold text-white">
                    {index + 1}
                  </span>
                  <span
                    className={`rounded-md border px-2.5 py-0.5 text-xs font-semibold ${badgeClass}`}
                  >
                    Priority {q.priority_rank}: {q.priority}
                  </span>
                  <span className="rounded-md bg-white px-2 py-0.5 text-xs font-medium text-slate-600 ring-1 ring-slate-200">
                    From: {q.source_status}
                  </span>
                </div>

                <label htmlFor={`question-input-${q.id}`} className="sr-only">
                  Edit question {index + 1}
                </label>
                <textarea
                  id={`question-input-${q.id}`}
                  rows={2}
                  value={q.question}
                  onChange={(e) => onQuestionChange(q.id, e.target.value)}
                  className="mt-2.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600"
                />

                <p className="mt-1.5 text-xs text-slate-600">
                  <strong>Why this priority:</strong> {q.reason}
                </p>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}
