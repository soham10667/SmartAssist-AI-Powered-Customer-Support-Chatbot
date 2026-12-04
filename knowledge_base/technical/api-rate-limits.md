---
title: API Rate Limits and HTTP 429 Handling
category: technical
tags: rate limit, 429, throttle, quota, requests per minute
---

# API Rate Limits and HTTP 429 Handling

To maintain fast response times and protect system stability, SmartAssist enforces per-IP and per-workspace rate limits.

## Default Rate Limits
- **Public Chat API (`POST /chat`):** 30 requests per minute per IP address on Starter; 120 requests/minute on Growth; 600 requests/minute on Pro.
- **Admin API (`/admin/*`):** 60 requests per minute per authenticated admin token.

## Handling `429 Too Many Requests`
When a rate limit is exceeded, the API responds with HTTP status `429` and a `Retry-After` header indicating how many seconds to wait.
- Implement **exponential backoff** (e.g., wait 1s, 2s, 4s) before retrying.
- Cache repeated static FAQ queries on your client side when possible.
- If your application needs a higher burst quota, upgrade to Pro or contact support for custom Enterprise limits.

