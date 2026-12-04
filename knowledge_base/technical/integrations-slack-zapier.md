---
title: Integrations with Slack, Email, and Zapier
category: technical
tags: integrations, slack, zapier, email, crm, notifications
---

# Integrations with Slack, Email, and Zapier

Connect SmartAssist to your existing support stack so your team gets alerted immediately when escalations occur.

## Available Integration Channels
- **Slack Alerts:** Route `escalation.created` webhook payloads to a dedicated `#support-escalations` channel using Slack Incoming Webhooks.
- **Zapier / Make:** Trigger automated workflows (create a Jira ticket, log a row in Google Sheets, or email an on-call engineer) whenever SmartAssist sends an escalation or negative feedback event.
- **Email Notifications:** Configure your support inbox address in Workspace Settings to receive daily digest summaries of unresolved escalation tickets.

## Note on Live Agent Handoff
Unless an external live-chat integration (such as Zendesk Chat or Intercom) is explicitly connected and active, SmartAssist creates an escalation ticket in your **Admin Escalation Queue** for human follow-up rather than transferring you to a live chat agent immediately.

