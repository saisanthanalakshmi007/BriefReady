import { useEffect, useState } from "react";
import { analyzeProjectRequest, submitClientReply } from "./api";
import AlertsSection from "./components/AlertsSection";
import BriefAndChecklist from "./components/BriefAndChecklist";
import ClassificationBoard from "./components/ClassificationBoard";
import ClientQuestions from "./components/ClientQuestions";
import ClientReplyLoop from "./components/ClientReplyLoop";
import DemoModeBanner from "./components/DemoModeBanner";
import Footer from "./components/Footer";
import Header from "./components/Header";
import HighlightedOriginal from "./components/HighlightedOriginal";
import RequestForm from "./components/RequestForm";
import demoSamples from "./data/demoSamples.json";

const SESSION_STORAGE_KEY = "briefready_session_v1";
const SESSION_TTL_MS = 2 * 60 * 60 * 1000; // 2 hours max in tab-scoped sessionStorage

function loadSavedSession() {
  try {
    if (typeof window === "undefined" || !window.sessionStorage) return null;
    const raw = window.sessionStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
      return null;
    }
    if (typeof parsed.expiresAt !== "number" || Date.now() > parsed.expiresAt) {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
      return null;
    }
    return parsed;
  } catch {
    try {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    } catch {
      // Ignore storage access errors
    }
    return null;
  }
}

export default function App() {
  const [savedInitial] = useState(() => loadSavedSession());

  const [requestText, setRequestText] = useState(() =>
    typeof savedInitial?.requestText === "string" ? savedInitial.requestText : ""
  );
  const [projectType, setProjectType] = useState(() =>
    typeof savedInitial?.projectType === "string" ? savedInitial.projectType : "website"
  );
  const [activeSampleReply, setActiveSampleReply] = useState(() =>
    typeof savedInitial?.activeSampleReply === "string" ? savedInitial.activeSampleReply : ""
  );
  const [activeDemoId, setActiveDemoId] = useState(() =>
    typeof savedInitial?.activeDemoId === "string" ? savedInitial.activeDemoId : null
  );

  const [analysis, setAnalysis] = useState(() =>
    savedInitial?.analysis && typeof savedInitial.analysis === "object" ? savedInitial.analysis : null
  );
  const [briefFields, setBriefFields] = useState(() =>
    Array.isArray(savedInitial?.briefFields) ? savedInitial.briefFields : []
  );
  const [deliverables, setDeliverables] = useState(() =>
    Array.isArray(savedInitial?.deliverables) ? savedInitial.deliverables : []
  );
  const [questions, setQuestions] = useState(() =>
    Array.isArray(savedInitial?.questions) ? savedInitial.questions : []
  );

  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [slowNotice, setSlowNotice] = useState(false);
  const [apiError, setApiError] = useState("");
  const [apiErrorStatus, setApiErrorStatus] = useState(null);
  const [retryCountdown, setRetryCountdown] = useState(0);

  const [replyText, setReplyText] = useState(() =>
    typeof savedInitial?.replyText === "string" ? savedInitial.replyText : ""
  );
  const [isReplying, setIsReplying] = useState(false);
  const [replyError, setReplyError] = useState("");
  const [replyErrorStatus, setReplyErrorStatus] = useState(null);
  const [resolvedSummaries, setResolvedSummaries] = useState(() =>
    Array.isArray(savedInitial?.resolvedSummaries) ? savedInitial.resolvedSummaries : []
  );
  const [lastReplyProcessed, setLastReplyProcessed] = useState(() =>
    Boolean(savedInitial?.lastReplyProcessed)
  );

  useEffect(() => {
    try {
      if (typeof window === "undefined" || !window.sessionStorage) return;
      const hasAnyData = Boolean(requestText || analysis || activeDemoId || replyText);
      if (!hasAnyData) {
        window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
        return;
      }
      const payload = {
        expiresAt: Date.now() + SESSION_TTL_MS,
        requestText,
        projectType,
        activeSampleReply,
        activeDemoId,
        analysis,
        briefFields,
        deliverables,
        questions,
        replyText,
        resolvedSummaries,
        lastReplyProcessed,
      };
      window.sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(payload));
    } catch {
      // Ignore storage quota or private-browsing errors
    }
  }, [
    requestText,
    projectType,
    activeSampleReply,
    activeDemoId,
    analysis,
    briefFields,
    deliverables,
    questions,
    replyText,
    resolvedSummaries,
    lastReplyProcessed,
  ]);

  useEffect(() => {
    if (!isAnalyzing && !isReplying) {
      setSlowNotice(false);
      return;
    }
    const timer = setTimeout(() => setSlowNotice(true), 4500);
    return () => clearTimeout(timer);
  }, [isAnalyzing, isReplying]);

  useEffect(() => {
    if (retryCountdown <= 0) return;
    const timer = setTimeout(() => setRetryCountdown((sec) => Math.max(0, sec - 1)), 1000);
    return () => clearTimeout(timer);
  }, [retryCountdown]);

  const activeDemoSample =
    activeDemoId ? demoSamples.find((s) => s.id === activeDemoId) || demoSamples[0] : null;
  const isDemoMode = Boolean(activeDemoSample);

  function applyResultState(data) {
    setAnalysis(data);
    setBriefFields(data.brief_fields || []);
    setDeliverables(data.deliverables_checklist || []);
    setQuestions(data.client_questions || []);
  }

  function handleLoadSample(sample) {
    setRequestText(sample.requestText);
    setProjectType(sample.projectType);
    setActiveSampleReply(sample.sampleReply || "");
    setApiError("");
    setApiErrorStatus(null);
    setReplyError("");
    setReplyErrorStatus(null);
  }

  function handleEnterDemoMode() {
    const preferred =
      demoSamples.find((s) => s.projectType === projectType) || demoSamples[0];
    setActiveDemoId(preferred.id);
    setResolvedSummaries([]);
    setLastReplyProcessed(false);
    setReplyError("");
    setReplyErrorStatus(null);
    applyResultState(preferred.analysis);
  }

  function handleSelectDemoSample(sampleId) {
    const found = demoSamples.find((s) => s.id === sampleId);
    if (!found) return;
    setActiveDemoId(found.id);
    setResolvedSummaries([]);
    setLastReplyProcessed(false);
    applyResultState(found.analysis);
  }

  function handleExitDemoMode() {
    setActiveDemoId(null);
    setAnalysis(null);
    setBriefFields([]);
    setDeliverables([]);
    setQuestions([]);
    setResolvedSummaries([]);
    setLastReplyProcessed(false);
    try {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    } catch {
      // Ignore storage access errors
    }
  }

  function handleClearSession() {
    setRequestText("");
    setProjectType("website");
    setActiveSampleReply("");
    setActiveDemoId(null);
    setAnalysis(null);
    setBriefFields([]);
    setDeliverables([]);
    setQuestions([]);
    setApiError("");
    setApiErrorStatus(null);
    setRetryCountdown(0);
    setReplyText("");
    setReplyError("");
    setReplyErrorStatus(null);
    setResolvedSummaries([]);
    setLastReplyProcessed(false);
    try {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    } catch {
      // Ignore storage access errors
    }
  }

  async function handleAnalyze() {
    if (isAnalyzing || retryCountdown > 0) return;
    setIsAnalyzing(true);
    setApiError("");
    setApiErrorStatus(null);
    setReplyError("");
    setReplyErrorStatus(null);
    setResolvedSummaries([]);
    setLastReplyProcessed(false);

    try {
      const data = await analyzeProjectRequest({ requestText, projectType });
      setActiveDemoId(null);
      applyResultState(data);
    } catch (err) {
      setApiError(err.message || "Unexpected error while analyzing the request.");
      setApiErrorStatus(err.status || null);
      if (err.status === 429) {
        const waitSec = err.retryAfterSeconds ? Math.min(err.retryAfterSeconds, 120) : 0;
        if (waitSec > 0) setRetryCountdown(waitSec);
      }
    } finally {
      setIsAnalyzing(false);
    }
  }

  async function handleReplySubmit() {
    if (!analysis || isDemoMode || isReplying || retryCountdown > 0) return;
    setIsReplying(true);
    setReplyError("");
    setReplyErrorStatus(null);

    try {
      const data = await submitClientReply({
        originalRequest: analysis.original_request,
        projectType: analysis.project_type,
        clientReply: replyText,
        previousResult: analysis,
      });
      applyResultState(data);
      setResolvedSummaries(data.resolved_summaries || []);
      setLastReplyProcessed(true);
      setReplyText("");
    } catch (err) {
      setReplyError(err.message || "Failed to process the client reply.");
      setReplyErrorStatus(err.status || null);
      if (err.status === 429) {
        const waitSec = err.retryAfterSeconds ? Math.min(err.retryAfterSeconds, 120) : 0;
        if (waitSec > 0) setRetryCountdown(waitSec);
      }
    } finally {
      setIsReplying(false);
    }
  }

  function handleBriefFieldChange(key, nextValue) {
    setBriefFields((prev) =>
      prev.map((field) => (field.key === key ? { ...field, value: nextValue } : field))
    );
  }

  function handleToggleDeliverable(id) {
    setDeliverables((prev) =>
      prev.map((d) => (d.id === id ? { ...d, checked: !d.checked } : d))
    );
  }

  function handleDeliverableLabelChange(id, nextLabel) {
    setDeliverables((prev) =>
      prev.map((d) => (d.id === id ? { ...d, label: nextLabel } : d))
    );
  }

  function handleQuestionChange(id, nextQuestion) {
    setQuestions((prev) =>
      prev.map((q) => (q.id === id ? { ...q, question: nextQuestion } : q))
    );
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 text-slate-900">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-md focus:bg-teal-700 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
      >
        Skip to main content
      </a>

      <Header
        hasSessionData={Boolean(requestText || analysis || isDemoMode)}
        onClearSession={handleClearSession}
      />

      <main id="main-content" className="mx-auto w-full max-w-7xl flex-1 space-y-6 px-4 py-6 sm:px-6 lg:px-8">
        <RequestForm
          requestText={requestText}
          onRequestTextChange={setRequestText}
          projectType={projectType}
          onProjectTypeChange={setProjectType}
          onLoadSample={handleLoadSample}
          onSubmit={handleAnalyze}
          onEnterDemoMode={handleEnterDemoMode}
          isLoading={isAnalyzing}
          slowNotice={slowNotice}
          apiError={apiError}
          apiErrorStatus={apiErrorStatus}
          retryCountdown={retryCountdown}
        />

        {!analysis ? (
          <section
            aria-label="Workspace empty state"
            className="rounded-xl border border-dashed border-slate-300 bg-white/70 p-8 text-center"
          >
            <h2 className="text-base font-semibold text-slate-900">
              Your structured brief will appear here
            </h2>
            <p className="mx-auto mt-1 max-w-xl text-sm text-slate-600">
              Paste a client message above (or pick a sample request) and click{" "}
              <span className="font-semibold text-slate-800">Analyze Request</span>{" "}
              to see verified quotes, vague wording, missing decisions, an editable brief, deliverables checklist, and client questions.
            </p>
          </section>
        ) : (
          <div className="space-y-6">
            {isDemoMode && (
              <DemoModeBanner
                demoSamples={demoSamples}
                activeSample={activeDemoSample}
                onSelectSample={handleSelectDemoSample}
                onRetryLive={handleAnalyze}
                onExitDemo={handleExitDemoMode}
                isLoading={isAnalyzing}
                retryCountdown={retryCountdown}
              />
            )}

            {analysis.detected_project_type_label && (
              <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-700 shadow-xs">
                <span className="font-semibold text-slate-900">Detected Domain(s):</span>
                <span className="rounded-full bg-teal-50 px-2.5 py-0.5 font-semibold text-teal-900 ring-1 ring-teal-200">
                  {analysis.detected_project_type_label}
                </span>
              </div>
            )}

            <HighlightedOriginal
              originalRequest={analysis.original_request}
              highlights={analysis.highlights}
              isDemoMode={isDemoMode}
            />

            <AlertsSection
              contradictions={analysis.contradictions}
              needsReview={analysis.needs_review}
              revised={analysis.revised}
              phased={analysis.phased}
            />

            <ClassificationBoard
              confirmed={analysis.confirmed}
              unclear={analysis.unclear}
              missing={analysis.missing}
            />

            <BriefAndChecklist
              briefFields={briefFields}
              onBriefFieldChange={handleBriefFieldChange}
              deliverables={deliverables}
              onToggleDeliverable={handleToggleDeliverable}
              onDeliverableLabelChange={handleDeliverableLabelChange}
              isDemoMode={isDemoMode}
            />

            <ClientQuestions
              questions={questions}
              onQuestionChange={handleQuestionChange}
              isDemoMode={isDemoMode}
            />

            <ClientReplyLoop
              replyText={replyText}
              onReplyTextChange={setReplyText}
              sampleReplyText={activeSampleReply}
              onSubmitReply={handleReplySubmit}
              isLoading={isReplying}
              replyError={replyError}
              replyErrorStatus={replyErrorStatus}
              retryCountdown={retryCountdown}
              resolvedSummaries={resolvedSummaries}
              lastReplyProcessed={lastReplyProcessed}
              isDemoMode={isDemoMode}
            />
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}
