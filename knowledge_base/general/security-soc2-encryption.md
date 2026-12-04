---
title: Security Practices, Encryption, and SOC 2 Overview
category: general
tags: security, encryption, tls, https, soc2, safety
---

# Security Practices, Encryption, and SOC 2 Overview

SmartAssist is built with defense-in-depth security controls to protect your account, API keys, and support records.

## Key Security Controls
- **Encryption in Transit & at Rest:** All web traffic uses TLS 1.2+ (HTTPS). Passwords are salted and hashed with `bcrypt`, and administrative tokens are signed JWTs.
- **Role-Based Access Control (RBAC):** Only authenticated administrators can view analytics, manage knowledge base articles, or review escalation tickets.
- **Prompt Injection Defense:** User messages are validated and sanitized to prevent unauthorized system prompt overrides or instruction leakage.
- **Rate Limiting:** Automated per-IP throttling protects APIs against abuse and denial-of-service spikes.

