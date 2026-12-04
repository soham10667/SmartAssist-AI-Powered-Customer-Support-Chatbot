---
title: Failed Payments and Automatic Retry Policy
category: billing
tags: failed payment, declined card, retry, grace period, overdue
---

# Failed Payments and Automatic Retry Policy

If a scheduled renewal charge fails, SmartAssist notifies the Workspace Owner by email and retries automatically before interrupting service.

## Retry Schedule and Grace Period
- **Day 0:** Initial charge fails; email alert sent with a direct link to update your payment card.
- **Days 3, 6, and 10:** Automatic payment retries occur.
- **14-Day Grace Period:** Your chatbot and admin dashboard stay online for 14 days so your customers experience zero downtime while you resolve the card issue.
- **Day 14+:** If payment still fails after all retries, paid features pause and the workspace reverts to read-only mode until settled.

## Common Reasons for Declined Payments
- Expired card or incorrect CVV/billing ZIP code.
- Bank fraud block on international or recurring SaaS charges (contact your bank to authorize `CODEANOVA*SMARTASSIST`).
- Insufficient credit limit.

