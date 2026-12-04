---
title: Configuring Webhooks and Retry Behavior
category: technical
tags: webhook, events, escalation, signature, hmac, retry
---

# Configuring Webhooks and Retry Behavior

Webhooks notify your external systems (such as Slack, Jira, or Zendesk) in real time when important events happen in SmartAssist.

## Supported Webhook Events
- `escalation.created` – Fired when a conversation is escalated to human support.
- `feedback.submitted` – Fired when a user submits a thumbs-up or thumbs-down rating.
- `knowledge.updated` – Fired when an admin adds, edits, or deletes a knowledge base article.

## Setup and Security
1. Go to **Workspace Settings > Developer > Webhooks > Add Endpoint**.
2. Enter an **HTTPS** destination URL and select the events to subscribe to.
3. Verify incoming requests using the `X-SmartAssist-Signature` HMAC-SHA256 header computed with your webhook signing secret.

## Retry Schedule
Your endpoint must respond with a `2xx` HTTP status within **5 seconds**. Failed deliveries are retried up to **5 times** with exponential backoff over 2 hours.

