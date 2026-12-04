---
title: Troubleshooting Slow Chatbot Responses or Timeouts
category: technical
tags: slow, latency, timeout, performance, troubleshooting
---

# Troubleshooting Slow Chatbot Responses or Timeouts

SmartAssist targets a response latency under **5 seconds** for 90% of queries. If you notice slower replies or occasional timeout messages, check the common causes below.

## Common Causes and Fixes
1. **First Request After Server Idle (Cold Start):** On free hosting tiers (Render/Railway), the server may sleep after 15 minutes of inactivity and take 15–30 seconds to wake up and load NLP/embedding models.
2. **Upstream LLM Rate Limit or Delay:** Heavy traffic on the Gemini free tier can cause temporary latency spikes. SmartAssist enforces a 10-second LLM timeout and automatically falls back to direct knowledge base excerpts if the LLM does not respond in time.
3. **Oversized Messages or Network Latency:** Very long pasted logs can slow embedding generation. Try summarizing error messages to the key error code and stack trace line.
4. **Local Network / Proxy Interference:** Test from a different browser tab or check `GET /health` to confirm backend availability.

