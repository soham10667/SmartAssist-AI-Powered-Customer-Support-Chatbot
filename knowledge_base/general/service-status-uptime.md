---
title: Service Status, Uptime, and Scheduled Maintenance
category: general
tags: status, uptime, outage, maintenance, downtime
---

# Service Status, Uptime, and Scheduled Maintenance

SmartAssist targets **99.9% monthly uptime** across the chat widget, REST API, and Admin Dashboard.

## Checking Live Service Status
- Check the real-time health endpoint (`GET /health`) or visit our status page at `status.codeanova-smartassist.com`.
- During rare partial outages or upstream LLM disruptions, SmartAssist automatically switches to knowledge-base excerpt fallback mode so users can still receive verified documentation snippets.

## Scheduled Maintenance Windows
Routine database and index maintenance is scheduled on **Sundays between 02:00 and 04:00 UTC** with zero-downtime rolling updates whenever possible. Planned maintenance exceeding 5 minutes is announced 48 hours in advance.

