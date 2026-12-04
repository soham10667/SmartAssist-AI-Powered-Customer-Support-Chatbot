---
title: Single Sign-On (SSO) and SAML 2.0 Setup
category: account
tags: sso, saml, okta, azure ad, google workspace, enterprise
---

# Single Sign-On (SSO) and SAML 2.0 Setup

Enterprise plan customers can enable SAML 2.0 Single Sign-On with identity providers such as Okta, Microsoft Entra ID (Azure AD), Google Workspace, and OneLogin.

## Prerequisites
- An active **Enterprise** subscription.
- Workspace **Owner** permissions in SmartAssist.
- Administrator access to your Identity Provider (IdP).

## Configuration Steps
1. Open **Workspace Settings > Security > Single Sign-On**.
2. Copy the SmartAssist **ACS URL** and **Entity ID**.
3. In your IdP, create a new SAML 2.0 application and paste the ACS URL and Entity ID. Map the `email` and `firstName` attributes.
4. Download your IdP's **Metadata XML** or copy the SSO Login URL and X.509 Certificate.
5. Upload the Metadata XML into SmartAssist and click **Test Connection**.
6. Once verified, toggle **Require SSO for all team members** if desired (Owners retain a backup login link for emergencies).

