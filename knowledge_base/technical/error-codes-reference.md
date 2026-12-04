---
title: Common API Error Codes Reference (400, 401, 403, 404, 429, 500)
category: technical
tags: error codes, 401, 403, 404, 422, 500, debugging
---

# Common API Error Codes Reference (400, 401, 403, 404, 429, 500)

Use this reference to diagnose HTTP error responses returned by the SmartAssist backend API.

## Error Codes
- **400 Bad Request / 422 Unprocessable Entity:** Request payload failed validation (for example, empty message text, invalid feedback rating other than `up` or `down`, or oversized input exceeding character limits).
- **401 Unauthorized:** Missing, malformed, or expired Bearer JWT token on an `/admin/*` endpoint. Re-authenticate via `POST /admin/login`.
- **403 Forbidden:** Authenticated user lacks the required `admin` role for the requested resource.
- **404 Not Found:** The requested `session_id`, `message_id`, `article_id`, or `ticket_id` does not exist.
- **429 Too Many Requests:** Per-IP rate limit exceeded. Wait for the `Retry-After` interval before retrying.
- **500 / 503 Service Error:** Unexpected server error or upstream Gemini outage. Check server logs and verify `GEMINI_API_KEY` in `.env`.

