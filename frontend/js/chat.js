/**
 * SmartAssist Customer Support Chat UI controller.
 */
(function () {
  const { request, escapeHtml, formatRichText, formatDate } = window.SmartAssistAPI;

  const SESSION_STORAGE_KEY = "smartassist_active_session_id";
  let activeSessionId = localStorage.getItem(SESSION_STORAGE_KEY) || null;
  let isSending = false;

  const chatMessagesEl = document.getElementById("chat-messages");
  const welcomePanelEl = document.getElementById("welcome-panel");
  const chatFormEl = document.getElementById("chat-form");
  const chatInputEl = document.getElementById("chat-input");
  const sendBtnEl = document.getElementById("send-btn");
  const sessionListEl = document.getElementById("session-list");
  const sessionIdLabelEl = document.getElementById("session-id-label");
  const sessionStatusBadgeEl = document.getElementById("session-status-badge");
  const newChatBtnEl = document.getElementById("new-chat-btn");
  const clearChatBtnEl = document.getElementById("clear-chat-btn");
  const mobileSidebarBtnEl = document.getElementById("mobile-sidebar-btn");
  const chatSidebarEl = document.getElementById("chat-sidebar");

  function setSessionStatus(status) {
    const normalized = (status || "active").toLowerCase();
    sessionStatusBadgeEl.className = "badge";
    if (normalized === "escalated") {
      sessionStatusBadgeEl.classList.add("badge-amber");
      sessionStatusBadgeEl.textContent = "Escalated";
    } else if (normalized === "resolved") {
      sessionStatusBadgeEl.classList.add("badge-blue");
      sessionStatusBadgeEl.textContent = "Resolved";
    } else {
      sessionStatusBadgeEl.classList.add("badge-green");
      sessionStatusBadgeEl.textContent = "Active";
    }
  }

  function updateSessionHeader(sessionId, status) {
    activeSessionId = sessionId;
    if (sessionId) {
      localStorage.setItem(SESSION_STORAGE_KEY, sessionId);
      sessionIdLabelEl.textContent = `Session: ${sessionId}`;
    } else {
      localStorage.removeItem(SESSION_STORAGE_KEY);
      sessionIdLabelEl.textContent = "New session";
    }
    setSessionStatus(status || "active");
  }

  function scrollToBottom() {
    chatMessagesEl.scrollTop = chatMessagesEl.scrollHeight;
  }

  function clearMessagePane(showWelcome = true) {
    chatMessagesEl.innerHTML = "";
    if (showWelcome && welcomePanelEl) {
      chatMessagesEl.appendChild(welcomePanelEl);
    }
  }

  function renderMessageBubble(msg) {
    if (welcomePanelEl && welcomePanelEl.parentElement === chatMessagesEl) {
      welcomePanelEl.remove();
    }

    const row = document.createElement("div");
    row.className = `msg-row ${msg.role === "user" ? "user" : "assistant"}`;

    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    bubble.innerHTML =
      msg.role === "user" ? escapeHtml(msg.content) : formatRichText(msg.content);
    row.appendChild(bubble);

    if (msg.role !== "user") {
      if (msg.escalated && msg.escalation_ticket_id) {
        const alert = document.createElement("div");
        alert.className = "escalation-alert";
        alert.innerHTML = `<strong>Escalation Ticket Created:</strong> ${escapeHtml(
          msg.escalation_ticket_id
        )} — Queued for human support review.`;
        row.appendChild(alert);
      }

      const meta = document.createElement("div");
      meta.className = "msg-meta";
      if (msg.intent) {
        meta.innerHTML += `<span>Intent: <strong>${escapeHtml(msg.intent)}</strong></span>`;
      }
      if (typeof msg.latency_ms === "number") {
        meta.innerHTML += `<span>${Math.round(msg.latency_ms)} ms</span>`;
      }
      if (msg.cached) {
        meta.innerHTML += `<span class="badge badge-blue">Cached</span>`;
      }
      if (Array.isArray(msg.sources) && msg.sources.length > 0) {
        msg.sources.forEach((src) => {
          meta.innerHTML += `<span class="source-tag">${escapeHtml(src.title)}</span>`;
        });
      }
      row.appendChild(meta);

      if (msg.message_id) {
        row.appendChild(buildFeedbackControls(msg.session_id || activeSessionId, msg.message_id));
      }
    }

    chatMessagesEl.appendChild(row);
    scrollToBottom();
  }

  function buildFeedbackControls(conversationId, messageId) {
    const wrapper = document.createElement("div");
    const bar = document.createElement("div");
    bar.className = "feedback-bar";

    const upBtn = document.createElement("button");
    upBtn.type = "button";
    upBtn.className = "fb-btn";
    upBtn.textContent = "👍 Helpful";

    const downBtn = document.createElement("button");
    downBtn.type = "button";
    downBtn.className = "fb-btn";
    downBtn.textContent = "👎 Needs work";

    const statusSpan = document.createElement("span");
    statusSpan.style.fontSize = "0.76rem";
    statusSpan.style.color = "var(--text-muted)";

    const commentBox = document.createElement("div");
    commentBox.className = "fb-comment-box hidden";
    commentBox.innerHTML = `
      <input type="text" placeholder="Optional feedback comment..." maxlength="1000" />
      <button type="button" class="btn btn-secondary btn-sm">Submit</button>
    `;

    let chosenRating = null;

    async function sendFeedback(rating, comment = null) {
      try {
        await request("/feedback", {
          method: "POST",
          body: {
            conversation_id: conversationId,
            message_id: messageId,
            rating,
            comment,
          },
        });
        statusSpan.textContent = "Feedback saved";
      } catch (err) {
        statusSpan.textContent = `Error: ${err.message}`;
      }
    }

    upBtn.addEventListener("click", async () => {
      chosenRating = "up";
      upBtn.className = "fb-btn selected-up";
      downBtn.className = "fb-btn";
      commentBox.classList.remove("hidden");
      await sendFeedback("up");
    });

    downBtn.addEventListener("click", async () => {
      chosenRating = "down";
      downBtn.className = "fb-btn selected-down";
      upBtn.className = "fb-btn";
      commentBox.classList.remove("hidden");
      await sendFeedback("down");
    });

    const commentInput = commentBox.querySelector("input");
    const commentSubmit = commentBox.querySelector("button");
    commentSubmit.addEventListener("click", async () => {
      if (!chosenRating) return;
      await sendFeedback(chosenRating, commentInput.value.trim() || null);
      commentBox.classList.add("hidden");
      statusSpan.textContent = "Thanks for the detailed feedback!";
    });

    bar.appendChild(upBtn);
    bar.appendChild(downBtn);
    bar.appendChild(statusSpan);
    wrapper.appendChild(bar);
    wrapper.appendChild(commentBox);
    return wrapper;
  }

  function showTypingIndicator() {
    const el = document.createElement("div");
    el.id = "typing-indicator";
    el.className = "typing-indicator";
    el.innerHTML = `<span class="typing-dot"></span><span class="typing-dot"></span><span class="typing-dot"></span>`;
    chatMessagesEl.appendChild(el);
    scrollToBottom();
  }

  function hideTypingIndicator() {
    const el = document.getElementById("typing-indicator");
    if (el) el.remove();
  }

  async function loadSessions() {
    try {
      const sessions = await request("/history/sessions?limit=30");
      sessionListEl.innerHTML = "";
      if (!sessions.length) {
        sessionListEl.innerHTML = `<div style="padding: 0.75rem; font-size: 0.85rem; color: var(--text-muted);">No previous conversations yet.</div>`;
        return;
      }

      sessions.forEach((sess) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = `session-item ${sess.session_id === activeSessionId ? "active" : ""}`;
        btn.innerHTML = `
          <div class="session-item-title">${escapeHtml(sess.title)}</div>
          <div class="session-item-meta">
            <span>${sess.message_count} msgs • ${escapeHtml(sess.status)}</span>
            <span>${escapeHtml(formatDate(sess.updated_at))}</span>
          </div>
        `;
        btn.addEventListener("click", async () => {
          await loadConversation(sess.session_id);
          chatSidebarEl.classList.remove("mobile-open");
        });
        sessionListEl.appendChild(btn);
      });
    } catch (err) {
      sessionListEl.innerHTML = `<div style="padding: 0.75rem; font-size: 0.85rem; color: var(--danger);">Failed to load sessions.</div>`;
    }
  }

  async function loadConversation(sessionId) {
    try {
      const data = await request(`/history?session_id=${encodeURIComponent(sessionId)}`);
      updateSessionHeader(data.session_id, data.status);
      clearMessagePane(false);
      if (!data.messages.length) {
        clearMessagePane(true);
      } else {
        data.messages.forEach((m) => {
          renderMessageBubble({
            session_id: data.session_id,
            message_id: m.id,
            role: m.role,
            content: m.content,
            intent: m.intent,
            sources: m.sources || [],
            latency_ms: m.latency_ms,
          });
        });
      }
      await loadSessions();
    } catch (err) {
      if (err.status === 404) {
        updateSessionHeader(null, "active");
        clearMessagePane(true);
      }
    }
  }

  async function sendMessage(text) {
    const trimmed = text.trim();
    if (!trimmed || isSending) return;

    isSending = true;
    sendBtnEl.disabled = true;
    chatInputEl.value = "";

    renderMessageBubble({ role: "user", content: trimmed });
    showTypingIndicator();

    try {
      const res = await request("/chat", {
        method: "POST",
        body: {
          session_id: activeSessionId,
          message: trimmed,
        },
      });
      hideTypingIndicator();
      updateSessionHeader(res.session_id, res.escalated ? "escalated" : "active");
      renderMessageBubble({
        session_id: res.session_id,
        message_id: res.message_id,
        role: "assistant",
        content: res.reply,
        intent: res.intent,
        sources: res.sources,
        escalated: res.escalated,
        escalation_ticket_id: res.escalation_ticket_id,
        cached: res.cached,
        latency_ms: res.latency_ms,
      });
      await loadSessions();
    } catch (err) {
      hideTypingIndicator();
      renderMessageBubble({
        role: "assistant",
        content: `Sorry, I encountered an error: ${err.message}`,
      });
    } finally {
      isSending = false;
      sendBtnEl.disabled = false;
      chatInputEl.focus();
    }
  }

  chatFormEl.addEventListener("submit", (e) => {
    e.preventDefault();
    sendMessage(chatInputEl.value);
  });

  document.querySelectorAll(".chip-btn").forEach((chip) => {
    chip.addEventListener("click", () => {
      const prompt = chip.getAttribute("data-prompt");
      if (prompt) sendMessage(prompt);
    });
  });

  newChatBtnEl.addEventListener("click", () => {
    updateSessionHeader(null, "active");
    clearMessagePane(true);
    loadSessions();
    chatSidebarEl.classList.remove("mobile-open");
    chatInputEl.focus();
  });

  clearChatBtnEl.addEventListener("click", async () => {
    if (!activeSessionId) {
      clearMessagePane(true);
      return;
    }
    try {
      await request(`/history?session_id=${encodeURIComponent(activeSessionId)}`, {
        method: "DELETE",
      });
    } catch (err) {
      // Ignore 404 if session was not saved yet
    }
    updateSessionHeader(null, "active");
    clearMessagePane(true);
    await loadSessions();
  });

  mobileSidebarBtnEl.addEventListener("click", () => {
    chatSidebarEl.classList.toggle("mobile-open");
  });

  // Boot sequence
  (async function initChat() {
    const params = new URLSearchParams(window.location.search);
    const initialQuery = params.get("q");

    if (initialQuery) {
      updateSessionHeader(null, "active");
      clearMessagePane(true);
      await loadSessions();
      await sendMessage(initialQuery);
      window.history.replaceState({}, "", "/chat.html");
      return;
    }

    if (activeSessionId) {
      await loadConversation(activeSessionId);
    } else {
      await loadSessions();
    }
  })();
})();

