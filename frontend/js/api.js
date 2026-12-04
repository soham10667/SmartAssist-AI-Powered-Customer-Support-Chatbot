/**
 * Shared API client and safe HTML/Markdown formatting utilities for SmartAssist.
 */
(function (global) {
  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatRichText(raw) {
    const escaped = escapeHtml(raw);
    // Safe inline bold and code formatting after HTML escaping
    let formatted = escaped
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");

    // Convert simple bullet lines into <ul><li>...</li></ul>
    const lines = formatted.split(/\r?\n/);
    const out = [];
    let inList = false;

    for (const line of lines) {
      const bulletMatch = line.match(/^\s*[-*]\s+(.+)$/);
      if (bulletMatch) {
        if (!inList) {
          out.push("<ul>");
          inList = true;
        }
        out.push(`<li>${bulletMatch[1]}</li>`);
      } else {
        if (inList) {
          out.push("</ul>");
          inList = false;
        }
        out.push(line ? `<p style="margin-bottom:0.35rem;">${line}</p>` : "");
      }
    }
    if (inList) {
      out.push("</ul>");
    }
    return out.join("") || "<p></p>";
  }

  function formatDate(isoStr) {
    if (!isoStr) return "";
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return isoStr;
    return d.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  async function request(path, options = {}) {
    const headers = Object.assign(
      { "Content-Type": "application/json" },
      options.headers || {}
    );

    const token = options.authToken;
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    if (options.adminKey) {
      headers["X-Admin-Key"] = options.adminKey;
    }

    const res = await fetch(path, {
      method: options.method || "GET",
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });

    const contentType = res.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await res.json().catch(() => ({}))
      : await res.text();

    if (!res.ok) {
      const detail =
        (data && typeof data === "object" && (data.detail || data.message)) ||
        `Request failed (${res.status})`;
      const err = new Error(detail);
      err.status = res.status;
      throw err;
    }
    return data;
  }

  global.SmartAssistAPI = {
    request,
    escapeHtml,
    formatRichText,
    formatDate,
  };
})(window);

