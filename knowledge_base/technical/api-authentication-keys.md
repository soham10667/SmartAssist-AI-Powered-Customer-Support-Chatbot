---
title: API Keys and Bearer Authentication
category: technical
tags: api key, bearer token, authentication, rest api, security
---

# API Keys and Bearer Authentication

SmartAssist provides a REST API so you can integrate automated support into your web app, mobile app, or internal helpdesk.

## Generating an API Key
1. Open **Workspace Settings > Developer > API Keys**.
2. Click **Create API Key**, give it a descriptive label (e.g., `Production Web Widget`), and choose its permission scope (`read`, `chat`, or `admin`).
3. Copy the key immediately—for security, the full secret is shown **only once**.

## Using the API Key
Include your key in the `Authorization` header of every HTTPS request:
`Authorization: Bearer sa_live_your_key_here`

Never embed private admin API keys in client-side JavaScript or public Git repositories. Rotate compromised keys immediately by clicking **Revoke** and generating a new key.

