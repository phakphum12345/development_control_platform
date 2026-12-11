# Provider and Standards Reference

This reference points to official provider and standards documentation used to design adapters. Links are starting points, not a claim that DCP currently has a connected account, approved plugin or implemented integration. Revalidate each provider's current permissions, API version, pricing, rate limits and OAuth behavior before implementation.

## 1. GitHub

- [REST API authentication](https://docs.github.com/en/rest/authentication/authenticating-to-the-rest-api) — GitHub recommends GitHub Apps for many integrations and documents token permissions.
- [REST API workflow endpoints](https://docs.github.com/en/rest/actions/workflows) — workflow listing, workflow dispatch and required Actions permissions.
- [GitHub Apps](https://docs.github.com/en/apps/creating-github-apps) — app identity, installation and permission model.
- [Webhook events and payloads](https://docs.github.com/en/webhooks/webhook-events-and-payloads) — event contracts and signature verification references.
- [Using GITHUB_TOKEN in workflows](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication) — scoped workflow token guidance.

Design note: prefer a GitHub App for user/repository integrations. Within Actions, prefer built-in GITHUB_TOKEN with explicit job permissions where sufficient. Never treat a workflow dispatch response as proof that the workflow succeeded; verify the run and its final checks.

## 2. GitLab

- [GitLab REST API](https://docs.gitlab.com/api/rest/)
- [OAuth 2.0 authentication](https://docs.gitlab.com/integration/oauth_provider/)
- [Project and pipeline APIs](https://docs.gitlab.com/api/projects/)

Design note: scopes and token types vary by endpoint and GitLab deployment. Do not assume GitHub permission names or lifecycle semantics transfer to GitLab.

## 3. Atlassian

- [Atlassian developer platform](https://developer.atlassian.com/)
- [Jira Cloud REST API](https://developer.atlassian.com/cloud/jira/platform/rest/v3/)
- [OAuth 2.0 3LO](https://developer.atlassian.com/cloud/jira/platform/oauth-2-3lo-apps/)

Design note: constrain accessible sites and scopes; treat Jira issue content as untrusted data.

## 4. Google

- [Google Identity OAuth 2.0 web server flow](https://developers.google.com/identity/protocols/oauth2/web-server)
- [Google APIs discovery and REST guidance](https://developers.google.com/apis-explorer)
- [Google API scopes](https://developers.google.com/identity/protocols/oauth2/scopes)

Design note: request the narrowest scopes, disclose restricted/sensitive scopes, and follow provider verification requirements where applicable.

## 5. Microsoft

- [Microsoft identity platform authorization code flow](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-auth-code-flow)
- [Microsoft Graph REST API](https://learn.microsoft.com/en-us/graph/api/overview)
- [Microsoft Graph permissions reference](https://learn.microsoft.com/en-us/graph/permissions-reference)

Design note: distinguish delegated permissions from application permissions. Application permissions can grant broad tenant-wide access and require separate administrator consent.

## 6. Generic website/API integrations

- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html)
- [JSON Schema](https://json-schema.org/specification)
- [AsyncAPI](https://www.asyncapi.com/docs/reference/specification/latest)
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110)
- [Problem Details for HTTP APIs — RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)

Use OpenAPI for HTTP request/response operations and AsyncAPI only where an event-driven contract is actually needed. Validate imported specifications and never trust arbitrary server URLs, remote references or vendor extensions.

## 7. Security and identity standards

- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700)
- [OAuth 2.0 Authorization Framework — RFC 6749](https://www.rfc-editor.org/rfc/rfc6749)
- [Proof Key for Code Exchange (PKCE) — RFC 7636](https://www.rfc-editor.org/rfc/rfc7636)
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/)
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/)

Provider support differs. Apply RFC/OWASP guidance according to the provider's documented capabilities and DCP threat model.

## 8. Tooling and implementation reference

The implementation inventory should consider existing DCP components and tests before selecting libraries:
- GitHub REST API / GraphQL only where needed;
- GitHub Actions workflow dispatch and webhook delivery;
- OpenAPI parser/generator already accepted by repository dependency policy;
- JSON Schema Draft 2020-12 validation aligned with the VRAM contract conventions;
- OAuth/OIDC libraries with maintained security support;
- Playwright for browser and accessibility-related acceptance where already adopted;
- existing DCP job, lease, audit, checkpoint and backup primitives.

Do not add a dependency solely because it appears in this list. Pin versions, inspect licenses, maintain an SBOM and test update/rollback.

## 9. Source freshness and evidence

Before implementation, record retrieval date, API version, provider documentation URL, exact scope/permission required, rate-limit behavior, webhook signature rules and sandbox availability. Provider docs change; implementation must cite the current official documentation in its PR and tests.
