import { FlaskConical, RefreshCw, X } from "lucide-react";

export default function DemoModeBanner({
  demoSamples,
  activeSample,
  onSelectSample,
  onRetryLive,
  onExitDemo,
  isLoading,
  retryCountdown = 0,
}) {
  return (
    <section
      aria-label="Demo mode notice"
      className="rounded-xl border-2 border-amber-400 bg-amber-50 p-5 shadow-sm sm:p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-2 rounded-md bg-amber-900 px-3 py-1 text-xs font-bold tracking-wider text-amber-50 uppercase">
            <FlaskConical className="h-4 w-4" aria-hidden="true" />
            <span>DEMO MODE – SAMPLE DATA</span>
          </div>
          <p className="text-sm font-medium text-amber-950">
            Live AI providers were unavailable, so your pasted request above was{" "}
            <strong>not analyzed</strong>. You are viewing precomputed sample results for{" "}
            <strong>{activeSample.title}</strong> ({activeSample.description}).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onRetryLive}
            disabled={isLoading || retryCountdown > 0}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg bg-teal-700 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} aria-hidden="true" />
            <span>
              {isLoading
                ? "Retrying Live Analysis..."
                : retryCountdown > 0
                  ? `Wait ${retryCountdown}s to Retry`
                  : "Retry Live Analysis"}
            </span>
          </button>

          <button
            type="button"
            onClick={onExitDemo}
            className="inline-flex min-h-[40px] items-center gap-1.5 rounded-lg border border-amber-300 bg-white px-3 py-2 text-xs font-semibold text-amber-950 transition hover:bg-amber-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-800"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Exit Demo Mode</span>
          </button>
        </div>
      </div>

      {/* Switch between precomputed sample scenarios */}
      <div className="mt-4 border-t border-amber-200 pt-3">
        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-amber-900">
          Switch precomputed sample
        </p>
        <div className="flex flex-wrap gap-2">
          {demoSamples.map((sample) => {
            const isSelected = sample.id === activeSample.id;
            return (
              <button
                key={sample.id}
                type="button"
                aria-pressed={isSelected}
                onClick={() => onSelectSample(sample.id)}
                className={`inline-flex min-h-[38px] items-center rounded-lg border px-3.5 py-1.5 text-xs font-semibold transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-800 ${
                  isSelected
                    ? "border-amber-900 bg-amber-900 text-white"
                    : "border-amber-300 bg-white text-amber-950 hover:bg-amber-100"
                }`}
              >
                {sample.title}
              </button>
            );
          })}
        </div>
      </div>
    </section>
  );
}
