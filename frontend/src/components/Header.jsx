import { FileCheck2, RotateCcw } from "lucide-react";

export default function Header({ hasSessionData, onClearSession }) {
  return (
    <header className="border-b border-slate-200 bg-slate-900 text-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-3">
          <div
            className="flex h-10 w-10 items-center justify-center rounded-lg bg-teal-500 text-slate-950 shadow-sm"
            aria-hidden="true"
          >
            <FileCheck2 className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
              BriefReady
            </h1>
            <p className="text-xs text-slate-300 sm:text-sm">
              Clear on what was said. Honest about what was not.
            </p>
          </div>
        </div>

        {hasSessionData && (
          <button
            type="button"
            onClick={onClearSession}
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3.5 py-2 text-sm font-medium text-slate-100 transition hover:bg-slate-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-400"
          >
            <RotateCcw className="h-4 w-4" aria-hidden="true" />
            <span>Clear Session</span>
          </button>
        )}
      </div>
    </header>
  );
}
