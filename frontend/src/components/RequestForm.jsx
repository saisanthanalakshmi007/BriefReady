import { useId, useState } from "react";
import { AlertCircle, FlaskConical, Loader2, RefreshCw, ShieldAlert, Sparkles } from "lucide-react";
import { PROJECT_TYPE_OPTIONS, SAMPLE_REQUESTS } from "../data/samples";

const MIN_CHARS = 5;
const MAX_CHARS = 8000;

export default function RequestForm({
  requestText,
  onRequestTextChange,
  projectType,
  onProjectTypeChange,
  onLoadSample,
  onSubmit,
  onEnterDemoMode,
  isLoading,
  slowNotice,
  apiError,
  apiErrorStatus,
  retryCountdown = 0,
}) {
  const textareaId = useId();
  const privacyId = useId();
  const errorId = useId();
  const [touched, setTouched] = useState(false);

  const trimmedLen = requestText.trim().length;
  const validationError =
    touched && trimmedLen < MIN_CHARS
      ? `Please paste at least ${MIN_CHARS} characters from a client request.`
      : requestText.length > MAX_CHARS
        ? `Request exceeds the ${MAX_CHARS.toLocaleString()} character limit.`
        : "";

  function handleSubmit(e) {
    e.preventDefault();
    setTouched(true);
    if (trimmedLen < MIN_CHARS || requestText.length > MAX_CHARS) {
      return;
    }
    onSubmit();
  }

  return (
    <section
      aria-labelledby="request-input-heading"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
        <div>
          <h2
            id="request-input-heading"
            className="text-lg font-semibold text-slate-900"
          >
            1. Paste Client Request
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Paste one chat message or email from your client. BriefReady separates verified facts from vague wording and missing decisions.
          </p>
        </div>
      </div>

      {/* Privacy & Responsible AI Notice */}
      <div
        id={privacyId}
        className="mt-4 flex items-start gap-3 rounded-lg border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-950 sm:text-sm"
      >
        <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-sky-700" aria-hidden="true" />
        <p>
          <strong>Privacy notice:</strong> Do not paste confidential client information, names, contact details, or secrets without permission. Submitted text is sent to an external AI provider (Gemini API, or Groq backup if enabled) for extraction and is not saved permanently by BriefReady.
        </p>
      </div>

      <form onSubmit={handleSubmit} noValidate className="mt-5 space-y-5">
        {/* Project-Type Selector (Improvement 3) */}
        <fieldset className="space-y-2.5">
          <legend className="text-sm font-semibold text-slate-900">
            Project type (selects decision checklist)
          </legend>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {PROJECT_TYPE_OPTIONS.map((option) => {
              const checked = projectType === option.value;
              const radioId = `ptype-${option.value}`;
              return (
                <label
                  key={option.value}
                  htmlFor={radioId}
                  className={`flex cursor-pointer items-start gap-3 rounded-lg border p-3.5 transition ${
                    checked
                      ? "border-teal-600 bg-teal-50/70 ring-1 ring-teal-600"
                      : "border-slate-200 bg-white hover:border-slate-300"
                  }`}
                >
                  <input
                    id={radioId}
                    type="radio"
                    name="project_type"
                    value={option.value}
                    checked={checked}
                    onChange={() => onProjectTypeChange(option.value)}
                    className="mt-1 h-4 w-4 accent-teal-600"
                  />
                  <span>
                    <span className="block text-sm font-semibold text-slate-900">
                      {option.label}
                    </span>
                    <span className="mt-0.5 block text-xs text-slate-600">
                      {option.description}
                    </span>
                  </span>
                </label>
              );
            })}
          </div>
        </fieldset>

        {/* Sample Request Quick Loader */}
        <div>
          <p className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">
            Or try a sample request
          </p>
          <div className="flex flex-wrap gap-2">
            {SAMPLE_REQUESTS.map((sample) => (
              <button
                key={sample.id}
                type="button"
                onClick={() => {
                  setTouched(false);
                  onLoadSample(sample);
                }}
                className="inline-flex min-h-[36px] items-center rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:border-teal-500 hover:bg-teal-50 hover:text-teal-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600"
              >
                {sample.label}
              </button>
            ))}
          </div>
        </div>

        {/* Request Textarea */}
        <div>
          <div className="flex items-baseline justify-between gap-2">
            <label
              htmlFor={textareaId}
              className="block text-sm font-semibold text-slate-900"
            >
              Client message <span className="text-rose-600" aria-hidden="true">*</span>
            </label>
            <span className="text-xs text-slate-500">
              {requestText.length.toLocaleString()} / {MAX_CHARS.toLocaleString()} characters
            </span>
          </div>

          <textarea
            id={textareaId}
            name="request_text"
            rows={5}
            required
            value={requestText}
            onChange={(e) => onRequestTextChange(e.target.value)}
            onBlur={() => setTouched(true)}
            aria-invalid={validationError ? "true" : "false"}
            aria-describedby={validationError ? `${privacyId} ${errorId}` : privacyId}
            placeholder='Example: "Build a modern website for my bakery as soon as possible."'
            className={`mt-2 block w-full rounded-lg border bg-white px-3.5 py-2.5 text-base text-slate-900 shadow-xs transition placeholder:text-slate-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600 ${
              validationError ? "border-rose-500 ring-1 ring-rose-500" : "border-slate-300"
            }`}
          />

          {validationError && (
            <p
              id={errorId}
              role="alert"
              className="mt-2 flex items-center gap-1.5 text-sm font-medium text-rose-700"
            >
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{validationError}</span>
            </p>
          )}
        </div>

        {/* API Failure Banner (Never fabricated!) */}
        {apiError && (
          <div
            role="alert"
            className={`flex items-start gap-3 rounded-lg border px-4 py-3 text-sm ${
              apiErrorStatus === 429
                ? "border-amber-300 bg-amber-50 text-amber-950"
                : "border-rose-300 bg-rose-50 text-rose-900"
            }`}
          >
            <AlertCircle
              className={`mt-0.5 h-5 w-5 shrink-0 ${
                apiErrorStatus === 429 ? "text-amber-700" : "text-rose-600"
              }`}
              aria-hidden="true"
            />
            <div className="flex-1">
              <p className="font-semibold">
                {apiErrorStatus === 429
                  ? "Live AI rate limit or quota reached (HTTP 429) — no brief was fabricated"
                  : "Live analysis failed — no brief was fabricated"}
              </p>
              <p className="mt-0.5">{apiError}</p>
              {retryCountdown > 0 && (
                <p className="mt-1 text-xs font-semibold">
                  Cooldown active: you can retry in {retryCountdown} second{retryCountdown === 1 ? "" : "s"}.
                </p>
              )}

              <div className="mt-3 flex flex-wrap items-center gap-2.5 border-t border-current/15 pt-3">
                <button
                  type="button"
                  onClick={() => {
                    setTouched(true);
                    if (trimmedLen >= MIN_CHARS && requestText.length <= MAX_CHARS) {
                      onSubmit();
                    }
                  }}
                  disabled={isLoading || retryCountdown > 0}
                  className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
                >
                  <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>
                    {retryCountdown > 0
                      ? `Retry in ${retryCountdown}s`
                      : "Retry Live Analysis"}
                  </span>
                </button>

                <button
                  type="button"
                  onClick={onEnterDemoMode}
                  className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-amber-400 bg-amber-100 px-3 py-1.5 text-xs font-semibold text-amber-950 transition hover:bg-amber-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-800"
                >
                  <FlaskConical className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Open Demo Mode (Sample Data)</span>
                </button>
              </div>
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-center gap-4">
          <button
            type="submit"
            disabled={isLoading || retryCountdown > 0}
            className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-lg bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
          >
            {isLoading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Analyzing &amp; Verifying Quotes...</span>
              </>
            ) : retryCountdown > 0 ? (
              <span>Wait {retryCountdown}s to Retry</span>
            ) : (
              <>
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                <span>Analyze Request</span>
              </>
            )}
          </button>

          {isLoading && slowNotice && (
            <p className="text-xs text-slate-600" role="status">
              Still working — the API server may be waking up from sleep. Please wait a few seconds.
            </p>
          )}
        </div>
      </form>
    </section>
  );
}
