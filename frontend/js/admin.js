/**
 * SmartAssist Admin Console controller (Protected Admin Key, Analytics, KB CRUD, Escalations, Logs).
 */
(function () {
  const { request, escapeHtml, formatDate } = window.SmartAssistAPI;

  const ADMIN_KEY_STORAGE = "smartassist_admin_key";
  let adminKey = sessionStorage.getItem(ADMIN_KEY_STORAGE) || null;
  let allArticles = [];
  let allEscalations = [];

  const adminKeyForm = document.getElementById("admin-key-form");
  const adminKeyInput = document.getElementById("admin-key-input");
  const unlockBtn = document.getElementById("unlock-admin-btn");
  const refreshBtn = document.getElementById("refresh-dashboard-btn");
  const lockBtn = document.getElementById("lock-admin-btn");
  const adminError = document.getElementById("admin-error");
  const lockedNotice = document.getElementById("admin-locked-notice");
  const dashboardView = document.getElementById("dashboard-view");

  const kbModal = document.getElementById("kb-modal");
  const kbModalTitle = document.getElementById("kb-modal-title");
  const kbModalError = document.getElementById("kb-modal-error");
  const kbForm = document.getElementById("kb-form");

  const transcriptModal = document.getElementById("transcript-modal");
  const transcriptBody = document.getElementById("transcript-body");

  function setUnlockedState(keyValue) {
    adminKey = keyValue || null;
    if (adminKey) {
      sessionStorage.setItem(ADMIN_KEY_STORAGE, adminKey);
      adminKeyInput.classList.add("hidden");
      unlockBtn.classList.add("hidden");
      refreshBtn.classList.remove("hidden");
      lockBtn.classList.remove("hidden");
      lockedNotice.classList.add("hidden");
      dashboardView.classList.remove("hidden");
      adminError.classList.add("hidden");
    } else {
      sessionStorage.removeItem(ADMIN_KEY_STORAGE);
      adminKeyInput.value = "";
      adminKeyInput.classList.remove("hidden");
      unlockBtn.classList.remove("hidden");
      refreshBtn.classList.add("hidden");
      lockBtn.classList.add("hidden");
      dashboardView.classList.add("hidden");
      lockedNotice.classList.remove("hidden");
    }
  }

  async function adminFetch(path, options = {}) {
    try {
      return await request(path, Object.assign({}, options, { adminKey }));
    } catch (err) {
      if (err.status === 401 || err.status === 403) {
        setUnlockedState(null);
        adminError.textContent = err.message || "Unauthorized. Please enter a valid Admin Key.";
        adminError.classList.remove("hidden");
      }
      throw err;
    }
  }

  async function loadAnalyticsAndFeedback() {
    const [analytics, feedbackList] = await Promise.all([
      adminFetch("/admin/analytics"),
      adminFetch("/admin/feedback?limit=25"),
    ]);

    document.getElementById("kpi-conversations").textContent = analytics.total_conversations;
    document.getElementById("kpi-queries").textContent = analytics.total_queries;
    document.getElementById("kpi-escalations").textContent =
      `${analytics.escalated_conversations} / ${analytics.pending_escalations}`;
    document.getElementById("kpi-satisfaction").textContent = `${analytics.satisfaction_rate}%`;
    document.getElementById("kpi-latency").textContent = `${analytics.avg_latency_ms} ms avg`;
    document.getElementById("kb-count-badge").textContent = `${analytics.total_articles} active articles`;
    document.getElementById("feedback-summary-text").textContent =
      `👍 ${analytics.feedback_up} positive • 👎 ${analytics.feedback_down} negative (${analytics.feedback_total} total)`;

    const chartEl = document.getElementById("intent-chart");
    const entries = Object.entries(analytics.intent_breakdown || {});
    if (!entries.length) {
      chartEl.innerHTML = `<p style="color:var(--text-muted);font-size:0.88rem;">No user queries recorded yet.</p>`;
    } else {
      const maxVal = Math.max(...entries.map(([, v]) => v), 1);
      chartEl.innerHTML = entries
        .sort((a, b) => b[1] - a[1])
        .map(([intent, count]) => {
          const pct = Math.round((count / maxVal) * 100);
          return `
            <div class="intent-bar-row">
              <span><strong>${escapeHtml(intent)}</strong></span>
              <div class="intent-bar-track">
                <div class="intent-bar-fill" style="width:${pct}%"></div>
              </div>
              <span style="text-align:right;color:var(--text-secondary);">${count}</span>
            </div>
          `;
        })
        .join("");
    }

    const fbBody = document.getElementById("feedback-table-body");
    if (!feedbackList.length) {
      fbBody.innerHTML = `<tr><td colspan="5" style="color:var(--text-muted);">No feedback submitted yet.</td></tr>`;
    } else {
      fbBody.innerHTML = feedbackList
        .map(
          (item) => `
          <tr>
            <td>
              <span class="badge ${item.rating === "up" ? "badge-green" : "badge-red"}">
                ${item.rating === "up" ? "👍 Up" : "👎 Down"}
              </span>
            </td>
            <td>${escapeHtml(item.comment || "—")}</td>
            <td style="color:var(--text-secondary);">${escapeHtml(item.assistant_excerpt)}...</td>
            <td><code>${escapeHtml(item.conversation_id)}</code></td>
            <td>${escapeHtml(formatDate(item.created_at))}</td>
          </tr>
        `
        )
        .join("");
    }
  }

  function renderArticlesTable() {
    const query = document.getElementById("kb-search").value.trim().toLowerCase();
    const cat = document.getElementById("kb-category-filter").value;
    const filtered = allArticles.filter((a) => {
      const matchesCat = !cat || a.category === cat;
      const matchesQuery =
        !query ||
        a.title.toLowerCase().includes(query) ||
        a.tags.toLowerCase().includes(query) ||
        a.content.toLowerCase().includes(query);
      return matchesCat && matchesQuery;
    });

    const tbody = document.getElementById("kb-table-body");
    if (!filtered.length) {
      tbody.innerHTML = `<tr><td colspan="6" style="color:var(--text-muted);">No matching articles found.</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered
      .map(
        (a) => `
        <tr>
          <td><strong>${escapeHtml(a.title)}</strong><br><small style="color:var(--text-muted);">${escapeHtml(a.slug)}</small></td>
          <td><span class="badge badge-blue">${escapeHtml(a.category)}</span></td>
          <td>${escapeHtml(a.tags || "—")}</td>
          <td>
            <span class="badge ${a.is_active ? "badge-green" : "badge-amber"}">
              ${a.is_active ? "Active" : "Inactive"}
            </span>
          </td>
          <td>${escapeHtml(formatDate(a.updated_at))}</td>
          <td style="white-space:nowrap;">
            <button class="btn btn-secondary btn-sm" data-edit-id="${a.id}">Edit</button>
            <button class="btn btn-danger btn-sm" data-delete-id="${a.id}">Delete</button>
          </td>
        </tr>
      `
      )
      .join("");

    tbody.querySelectorAll("[data-edit-id]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const id = Number(btn.getAttribute("data-edit-id"));
        const article = allArticles.find((item) => item.id === id);
        if (article) openKbModal(article);
      });
    });

    tbody.querySelectorAll("[data-delete-id]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const id = Number(btn.getAttribute("data-delete-id"));
        if (!confirm("Delete this knowledge article? It will be removed from ChromaDB immediately.")) return;
        await adminFetch(`/admin/knowledge/${id}`, { method: "DELETE" });
        await Promise.all([loadArticles(), loadAnalyticsAndFeedback()]);
      });
    });
  }

  async function loadArticles() {
    allArticles = await adminFetch("/admin/knowledge");
    renderArticlesTable();
  }

  function renderEscalationsTable() {
    const statusFilter = document.getElementById("escalation-status-filter").value;
    const filtered = allEscalations.filter((e) => !statusFilter || e.status === statusFilter);
    const tbody = document.getElementById("escalations-table-body");

    if (!filtered.length) {
      tbody.innerHTML = `<tr><td colspan="6" style="color:var(--text-muted);">No escalation tickets match the filter.</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered
      .map((esc) => {
        const badgeClass =
          esc.status === "resolved"
            ? "badge-green"
            : esc.status === "in_review"
            ? "badge-blue"
            : "badge-amber";
        return `
          <tr>
            <td>
              <strong>${escapeHtml(esc.ticket_id)}</strong><br>
              <small style="color:var(--text-muted);">${escapeHtml(formatDate(esc.created_at))}</small><br>
              <button class="btn btn-secondary btn-sm" style="margin-top:0.35rem;" data-view-conv="${escapeHtml(
                esc.conversation_id
              )}">View Chat</button>
            </td>
            <td>
              <span class="badge badge-red" style="margin-bottom:0.35rem;">${escapeHtml(esc.reason)}</span>
              <div>${escapeHtml(esc.trigger_message)}</div>
            </td>
            <td>${esc.confidence !== null && esc.confidence !== undefined ? esc.confidence.toFixed(2) : "—"}</td>
            <td>
              <span class="badge ${badgeClass}" style="margin-bottom:0.4rem;">${escapeHtml(esc.status)}</span>
              <select class="form-control" style="min-width:120px;padding:0.35rem;" data-status-select="${escapeHtml(
                esc.ticket_id
              )}">
                <option value="pending" ${esc.status === "pending" ? "selected" : ""}>pending</option>
                <option value="in_review" ${esc.status === "in_review" ? "selected" : ""}>in_review</option>
                <option value="resolved" ${esc.status === "resolved" ? "selected" : ""}>resolved</option>
              </select>
            </td>
            <td>
              <input type="text" class="form-control" style="min-width:180px;padding:0.35rem;" value="${escapeHtml(
                esc.admin_notes || ""
              )}" placeholder="Resolution notes..." data-notes-input="${escapeHtml(esc.ticket_id)}" />
            </td>
            <td>
              <button class="btn btn-primary btn-sm" data-save-ticket="${escapeHtml(esc.ticket_id)}">Update</button>
            </td>
          </tr>
        `;
      })
      .join("");

    tbody.querySelectorAll("[data-view-conv]").forEach((btn) => {
      btn.addEventListener("click", () => openTranscriptModal(btn.getAttribute("data-view-conv")));
    });

    tbody.querySelectorAll("[data-save-ticket]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const ticketId = btn.getAttribute("data-save-ticket");
        const statusSel = tbody.querySelector(`[data-status-select="${ticketId}"]`);
        const notesInput = tbody.querySelector(`[data-notes-input="${ticketId}"]`);
        btn.disabled = true;
        try {
          await adminFetch(`/admin/escalations/${encodeURIComponent(ticketId)}`, {
            method: "PATCH",
            body: {
              status: statusSel.value,
              admin_notes: notesInput.value.trim() || null,
            },
          });
          await Promise.all([loadEscalations(), loadAnalyticsAndFeedback()]);
        } finally {
          btn.disabled = false;
        }
      });
    });
  }

  async function loadEscalations() {
    allEscalations = await adminFetch("/admin/escalations");
    renderEscalationsTable();
  }

  async function loadConversations() {
    const convs = await adminFetch("/admin/conversations?limit=50");
    const tbody = document.getElementById("conversations-table-body");
    if (!convs.length) {
      tbody.innerHTML = `<tr><td colspan="6" style="color:var(--text-muted);">No conversations recorded yet.</td></tr>`;
      return;
    }

    tbody.innerHTML = convs
      .map(
        (c) => `
        <tr>
          <td><code>${escapeHtml(c.session_id)}</code></td>
          <td>${escapeHtml(c.title)}</td>
          <td><span class="badge ${c.status === "escalated" ? "badge-amber" : "badge-green"}">${escapeHtml(
          c.status
        )}</span></td>
          <td>${c.message_count}</td>
          <td>${escapeHtml(formatDate(c.updated_at))}</td>
          <td>
            <button class="btn btn-secondary btn-sm" data-transcript-id="${escapeHtml(
              c.session_id
            )}">View Transcript</button>
          </td>
        </tr>
      `
      )
      .join("");

    tbody.querySelectorAll("[data-transcript-id]").forEach((btn) => {
      btn.addEventListener("click", () => openTranscriptModal(btn.getAttribute("data-transcript-id")));
    });
  }

  async function openTranscriptModal(sessionId) {
    document.getElementById("transcript-modal-title").textContent = `Transcript: ${sessionId}`;
    transcriptBody.innerHTML = `<p style="color:var(--text-muted);">Loading transcript...</p>`;
    transcriptModal.classList.add("open");
    try {
      const data = await request(`/history?session_id=${encodeURIComponent(sessionId)}`);
      transcriptBody.innerHTML = data.messages
        .map(
          (m) => `
          <div style="padding:0.75rem;border-radius:8px;background:${
            m.role === "user" ? "#eef4ff" : "#f8fafc"
          };border:1px solid var(--border-color);">
            <div style="font-size:0.76rem;color:var(--text-muted);margin-bottom:0.25rem;">
              <strong>${escapeHtml(m.role.toUpperCase())}</strong>
              ${m.intent ? ` • Intent: ${escapeHtml(m.intent)}` : ""}
              • ${escapeHtml(formatDate(m.created_at))}
            </div>
            <div style="font-size:0.9rem;white-space:pre-wrap;">${escapeHtml(m.content)}</div>
          </div>
        `
        )
        .join("");
    } catch (err) {
      transcriptBody.innerHTML = `<p style="color:var(--danger);">${escapeHtml(err.message)}</p>`;
    }
  }

  function openKbModal(article = null) {
    kbModalError.classList.add("hidden");
    document.getElementById("kb-edit-id").value = article ? article.id : "";
    document.getElementById("kb-title").value = article ? article.title : "";
    document.getElementById("kb-category").value = article ? article.category : "general";
    document.getElementById("kb-tags").value = article ? article.tags : "";
    document.getElementById("kb-content").value = article ? article.content : "";
    document.getElementById("kb-active").checked = article ? Boolean(article.is_active) : true;
    kbModalTitle.textContent = article ? "Edit Knowledge Article" : "Add Knowledge Article";
    kbModal.classList.add("open");
  }

  async function refreshAllDashboard() {
    await Promise.all([
      loadAnalyticsAndFeedback(),
      loadArticles(),
      loadEscalations(),
      loadConversations(),
    ]);
  }

  adminKeyForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const entered = adminKeyInput.value.trim();
    if (!entered) return;
    adminError.classList.add("hidden");
    unlockBtn.disabled = true;
    unlockBtn.textContent = "Checking...";
    try {
      // Validate key before revealing dashboard
      await request("/admin/analytics", { adminKey: entered });
      setUnlockedState(entered);
      await refreshAllDashboard();
    } catch (err) {
      setUnlockedState(null);
      adminError.textContent =
        err.status === 401 || err.status === 403
          ? "Invalid Admin Key. Check ADMIN_PASSWORD in .env (default: ChangeMe123!)."
          : err.message || "Failed to unlock Admin Console.";
      adminError.classList.remove("hidden");
    } finally {
      unlockBtn.disabled = false;
      unlockBtn.textContent = "Unlock";
    }
  });

  lockBtn.addEventListener("click", () => setUnlockedState(null));
  refreshBtn.addEventListener("click", refreshAllDashboard);

  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-pane").forEach((p) => p.classList.add("hidden"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.getAttribute("data-tab")}`).classList.remove("hidden");
    });
  });

  document.getElementById("kb-search").addEventListener("input", renderArticlesTable);
  document.getElementById("kb-category-filter").addEventListener("change", renderArticlesTable);
  document.getElementById("escalation-status-filter").addEventListener("change", renderEscalationsTable);

  document.getElementById("add-article-btn").addEventListener("click", () => openKbModal(null));
  document.getElementById("kb-modal-close").addEventListener("click", () => kbModal.classList.remove("open"));
  document.getElementById("kb-modal-cancel").addEventListener("click", () => kbModal.classList.remove("open"));
  document.getElementById("transcript-modal-close").addEventListener("click", () => transcriptModal.classList.remove("open"));

  kbForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    kbModalError.classList.add("hidden");
    const editId = document.getElementById("kb-edit-id").value;
    const payload = {
      title: document.getElementById("kb-title").value.trim(),
      category: document.getElementById("kb-category").value,
      tags: document.getElementById("kb-tags").value.trim(),
      content: document.getElementById("kb-content").value.trim(),
      is_active: document.getElementById("kb-active").checked,
    };

    try {
      if (editId) {
        await adminFetch(`/admin/knowledge/${editId}`, { method: "PUT", body: payload });
      } else {
        await adminFetch("/admin/knowledge", { method: "POST", body: payload });
      }
      kbModal.classList.remove("open");
      await Promise.all([loadArticles(), loadAnalyticsAndFeedback()]);
    } catch (err) {
      kbModalError.textContent = err.message;
      kbModalError.classList.remove("hidden");
    }
  });

  if (adminKey) {
    setUnlockedState(adminKey);
    refreshAllDashboard().catch(() => {});
  }
})();
