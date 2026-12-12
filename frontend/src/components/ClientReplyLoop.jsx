import { useEffect, useId, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2, Reply } from "lucide-react";

export default function ClientReplyLoop({
  replyText,
  onReplyTextChange,
  sampleReplyText,
  onSubmitReply,
  isLoading,
  replyError,
  replyErrorStatus,
  retryCountdown = 0,
  resolvedSummaries = [],
  lastReplyProcessed,
  isDemoMode = false,
}) {
  const replyId = useId();
  const errorId = useId();
  const [showValidationError, setShowValidationError] = useState(false);

  const tooShort = showValidationError && replyText.trim().length < 5;

  useEffect(() => {
    if (lastReplyProcessed) {
      setShowValidationError(false);
    }
  }, [lastReplyProcessed]);

  function handleSubmit(e) {
    e.preventDefault();
    if (replyText.trim().length < 5) {
      setShowValidationError(true);
      return;
    }
    setShowValidationError(false);
    onSubmitReply();
  }

  return (
    <section
      aria-labelledby="reply-loop-heading"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
        <div className="flex items-center gap-2">
          <Reply className="h-5 w-5 text-sky-700" aria-hidden="true" />
          <div>
            <h2 id="reply-loop-heading" className="text-lg font-semibold text-slate-900">
              6. Client Reply Loop
            </h2>
            <p className="text-xs text-slate-600">
              Paste your client&apos;s reply below. BriefReady verifies quotes against the reply, updates answered items, and keeps unanswered questions open.
            </p>
          </div>
        </div>

        {sampleReplyText && (
          <button
            type="button"
            onClick={() => {
              setShowValidationError(false);
              onReplyTextChange(sampleReplyText);
            }}
            className="inline-flex min-h-[36px] items-center rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:border-sky-500 hover:bg-sky-50 hover:text-sky-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-600"
          >
            Load sample client reply
          </button>
        )}
      </div>

      {lastReplyProcessed && (
        <div
          role="status"
          className="mt-4 rounded-lg border border-teal-200 bg-teal-50 p-4 text-sm text-teal-950"
        >
          <div className="flex items-center gap-2 font-semibold">
            <CheckCircle2 className="h-4 w-4 text-teal-700" aria-hidden="true" />
            <span>
              Reply verified: {resolvedSummaries.length} update
              {resolvedSummaries.length === 1 ? "" : "s"} applied from the client&apos;s reply
            </span>
          </div>
          {resolvedSummaries.length > 0 ? (
            <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-teal-900">
              {resolvedSummaries.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-1 text-xs text-teal-900">
              No unresolved questions were concretely answered by this reply — open questions remain unchanged.
            </p>
          )}
        </div>
      )}

      {isDemoMode ? (
        <div
          role="status"
          className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950"
        >
          Live Client Reply verification is unavailable in <strong>DEMO MODE – SAMPLE DATA</strong>. Use{" "}
          <strong>Retry Live Analysis</strong> above when live AI providers are available.
        </div>
      ) : (
        <form onSubmit={handleSubmit} noValidate className="mt-4 space-y-4">
        <div>
          <label
            htmlFor={replyId}
            className="block text-sm font-semibold text-slate-900"
          >
            Paste client&apos;s reply
          </label>
          <textarea
            id={replyId}
            name="client_reply"
            rows={3}
            required
            value={replyText}
            onChange={(e) => {
              if (showValidationError && e.target.value.trim().length >= 5) {
                setShowValidationError(false);
              }
              onReplyTextChange(e.target.value);
            }}
            aria-invalid={tooShort ? "true" : "false"}
            aria-describedby={tooShort ? errorId : undefined}
            placeholder='Example: "We need 4 pages: Home, Menu, About, and Contact. Launch by 15 February. We will send all photos."'
            className={`mt-1.5 block w-full rounded-lg border px-3.5 py-2.5 text-sm text-slate-900 shadow-xs focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-700 ${
              tooShort ? "border-rose-500 ring-1 ring-rose-500" : "border-slate-300"
            }`}
          />
          {tooShort && (
            <p
              id={errorId}
              role="alert"
              className="mt-1.5 flex items-center gap-1.5 text-xs font-medium text-rose-700"
            >
              <AlertCircle className="h-4 w-4" aria-hidden="true" />
              <span>Please paste at least 5 characters from the client&apos;s reply.</span>
            </p>
          )}
        </div>

        {replyError && (
          <div
            role="alert"
            className={`flex items-start gap-2.5 rounded-lg border px-4 py-3 text-sm ${
              replyErrorStatus === 429
                ? "border-amber-300 bg-amber-50 text-amber-950"
                : "border-rose-300 bg-rose-50 text-rose-900"
            }`}
          >
            <AlertCircle
              className={`mt-0.5 h-4 w-4 shrink-0 ${
                replyErrorStatus === 429 ? "text-amber-700" : "text-rose-600"
              }`}
              aria-hidden="true"
            />
            <div>
              <p>{replyError}</p>
              {retryCountdown > 0 && (
                <p className="mt-1 text-xs font-semibold">
                  Cooldown active: you can retry in {retryCountdown} second{retryCountdown === 1 ? "" : "s"}.
                </p>
              )}
            </div>
          </div>
        )}

        <button
          type="submit"
          disabled={isLoading || retryCountdown > 0}
          className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-sky-700 px-4 py-2 text-sm font-semibold text-white transition hover:bg-sky-800 disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-700"
        >
          {isLoading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Verifying Reply...</span>
            </>
          ) : retryCountdown > 0 ? (
            <span>Wait {retryCountdown}s to Retry</span>
          ) : (
            <>
              <Reply className="h-4 w-4" aria-hidden="true" />
              <span>Update Brief from Reply</span>
            </>
          )}
        </button>
      </form>
      )}
    </section>
  );
}
