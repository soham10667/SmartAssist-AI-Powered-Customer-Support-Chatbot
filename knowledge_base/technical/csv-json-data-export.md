---
title: Exporting Conversation Logs and Feedback Data (CSV / JSON)
category: technical
tags: export, csv, json, analytics, logs, backup
---

# Exporting Conversation Logs and Feedback Data (CSV / JSON)

Workspace admins can review and export historical conversation logs, escalation records, and user feedback for reporting or compliance audits.

## Exporting via Admin Dashboard or API
1. Sign in to the **Admin Dashboard** (`admin.html`).
2. Open the **Conversations & Logs** or **Analytics** section to inspect session transcripts, intents, confidence scores, and feedback ratings.
3. Use the **Admin API** (`GET /admin/analytics` and `GET /admin/conversations`) with your Bearer JWT token to retrieve structured JSON data programmatically for BI tools or Python scripts.

## Retention Window
- **Starter:** 30 days of conversation history.
- **Growth:** 1 year of conversation history.
- **Pro & Enterprise:** Unlimited retention with scheduled automated backups.

