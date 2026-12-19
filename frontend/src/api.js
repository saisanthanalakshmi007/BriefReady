const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");

const REQUEST_TIMEOUT_MS = 75000; // Covers Render cold starts + 60s backend Gemini timeout

function parseRetryAfterHeader(response, detailText = "") {
  const raw = response.headers.get("Retry-After") || response.headers.get("retry-after");
  if (raw) {
    const trimmed = raw.trim();
    const numeric = Number(trimmed);
    if (!Number.isNaN(numeric) && numeric > 0) {
      return Math.ceil(numeric);
    }
    const parsedDate = Date.parse(trimmed);
    if (!Number.isNaN(parsedDate)) {
      const deltaSec = Math.ceil((parsedDate - Date.now()) / 1000);
      if (deltaSec > 0) return deltaSec;
    }
  }
  if (response.status === 429 && detailText) {
    const match = detailText.match(/(?:wait|retry\s+(?:in|after))\s+(\d+)\s*seconds?/i);
    if (match) {
      return Number(match[1]);
    }
  }
  return null;
}

async function requestWithTimeout(path, options = {}) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
      signal: controller.signal,
    });

    let data = null;
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      data = await response.json();
    }

    if (!response.ok) {
      let detail = `Server returned an error (HTTP ${response.status}).`;
      if (data) {
        if (typeof data.detail === "string") {
          detail = data.detail;
        } else if (Array.isArray(data.detail) && data.detail.length > 0) {
          detail = data.detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
        } else if (typeof data.message === "string") {
          detail = data.message;
        }
      }
      const error = new Error(detail);
      error.status = response.status;
      error.retryAfterSeconds = parseRetryAfterHeader(response, detail);
      throw error;
    }

    return data;
  } catch (err) {
    if (err.name === "AbortError") {
      throw new Error(
        "The request timed out. If the server was waking up from sleep, please try again in a few seconds."
      );
    }
    if (err instanceof TypeError) {
      throw new Error(
        "Could not reach the BriefReady API server. Check that the backend is running and reachable."
      );
    }
    throw err;
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function analyzeProjectRequest({ requestText, projectType }) {
  return requestWithTimeout("/api/analyze", {
    method: "POST",
    body: JSON.stringify({
      request_text: requestText,
      project_type: projectType,
    }),
  });
}

export async function submitClientReply({
  originalRequest,
  projectType,
  clientReply,
  previousResult,
}) {
  return requestWithTimeout("/api/reply", {
    method: "POST",
    body: JSON.stringify({
      original_request: originalRequest,
      project_type: projectType,
      client_reply: clientReply,
      previous_confirmed: previousResult.confirmed || [],
      previous_unclear: previousResult.unclear || [],
      previous_missing: previousResult.missing || [],
      previous_needs_review: previousResult.needs_review || [],
      previous_contradictions: previousResult.contradictions || [],
      previous_revised: previousResult.revised || [],
      previous_phased: previousResult.phased || [],
    }),
  });
}

export async function checkApiHealth() {
  return requestWithTimeout("/health", { method: "GET" });
}
