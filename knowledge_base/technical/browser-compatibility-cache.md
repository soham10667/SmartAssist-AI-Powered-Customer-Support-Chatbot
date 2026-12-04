---
title: Supported Browsers and Clearing Cache
category: technical
tags: browser, chrome, firefox, safari, cache, ui bug, blank page
---

# Supported Browsers and Clearing Cache

SmartAssist's web interface and Admin Dashboard are tested across modern desktop and mobile browsers.

## Officially Supported Browsers
- Google Chrome (latest 2 major versions)
- Mozilla Firefox (latest 2 major versions)
- Apple Safari (macOS 13+ and iOS 16+)
- Microsoft Edge (Chromium-based, latest 2 versions)

Internet Explorer 11 is **not supported**.

## Fixing UI Glitches or Stale Dashboard Views
If buttons appear unresponsive or recent updates do not show up:
1. Perform a hard refresh (`Ctrl + Shift + R` on Windows/Linux, `Cmd + Shift + R` on macOS).
2. Clear site cookies and `localStorage` if an expired admin session token is stuck.
3. Disable aggressive ad-blockers or privacy extensions that block `fetch` requests to your API domain.

