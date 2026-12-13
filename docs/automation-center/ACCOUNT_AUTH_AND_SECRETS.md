# Account Authorization and Secret Management

## 1. Authorization model

DCP acts only within a provider authorization explicitly granted by the user or tenant administrator. The user account remains owned by the provider. DCP stores a scoped connection reference and encrypted credential material; it must never ask for or store the provider account password.

Preferred methods, in order:
1. Provider-supported OAuth 2.0 authorization-code flow with PKCE for public clients and wherever supported.
2. Provider-supported GitHub App or equivalent application installation/user authorization.
3. Provider-supported service account or workload identity for server-to-server automation, only when tenant policy allows.
4. API key or token entered by the user only when the provider does not offer a safer delegated flow and policy explicitly accepts it.

Do not use implicit flow, password grant, browser cookie import or session scraping.

## 2. OAuth connection flow

1. User selects provider and reviews scopes/data/actions.
2. DCP creates a high-entropy, single-use `state`; creates PKCE verifier/challenge when applicable.
3. Browser is redirected to the provider's registered authorization endpoint.
4. Callback validates state, callback URI, issuer and authorization response; code is exchanged server-side.
5. DCP validates token audience/issuer/scopes/expiry where provider supports introspection or documented metadata.
6. Credential is encrypted and stored under a connection ID bound to tenant, principal, provider, plugin and scope set.
7. DCP performs a minimal read-only connection test.
8. UI displays connected identity, granted scopes, expiry/refresh state and disconnect action.

Never put access tokens, refresh tokens or client secrets in browser local storage, URL query strings, analytics, job payloads or logs.

## 3. Connection record

Persist only metadata required to operate and audit:
- connection ID and owner scope;
- provider and plugin ID/version;
- external subject/account ID and display label (minimized);
- granted scopes and requested-scope decision;
- encrypted secret reference, not raw secret in general-purpose rows;
- token issue/expiry and refresh status;
- created/updated/revoked timestamps;
- consent version, actor and authorization evidence;
- last successful read-only health check.

Never store account passwords, recovery codes, MFA secrets or browser session cookies.

## 4. Secret vault boundary

- Encrypt credentials at rest with envelope encryption backed by an approved KMS or OS-protected credential store.
- Separate encryption keys from the database and repository.
- Bind secret access to tenant, principal, plugin, operation and short lease.
- Decrypt only inside the trusted adapter boundary; avoid returning secret bytes to API callers.
- Rotate encryption keys and provider credentials with a documented procedure.
- Redact Authorization headers, cookies, query tokens and sensitive response fields from logs.
- Prevent secrets in crash dumps, exception text, telemetry and test snapshots.
- Back up encrypted data only under approved backup policy; test restore and key recovery separately.

A vault is a required security dependency. Do not ship real OAuth connections if no reviewed secret-storage implementation is available.

## 5. Revocation and disconnect

Disconnect must:
- mark the connection REVOKED before asynchronous cleanup;
- prevent new jobs from using it immediately;
- cancel or safely fence in-flight jobs according to provider and job semantics;
- attempt provider-side revocation when supported;
- erase encrypted credential material according to retention and legal policy;
- preserve non-secret audit evidence;
- invalidate cached access tokens and refresh leases.

A failed provider revocation call is reported as PARTIAL, not SUCCESS. DCP-side access is still blocked.

## 6. Multi-account and multi-tenant rules

- Multiple accounts per provider are allowed when explicitly connected.
- Every connection has explicit owner scope; never infer tenant from email or provider organization name.
- A job must select a connection the caller is authorized to use.
- Cross-tenant connection ID substitution must fail without revealing whether the foreign connection exists.
- Platform-owned service connections are a separate namespace and require explicit platform policy.
- User consent does not automatically grant tenant-wide use; an administrator may be required for shared connections.

## 7. User experience

Before consent, show provider name, publisher, requested scopes, purpose, data accessed, write/delete permissions, connection owner, retention and disconnect behavior. After consent, show actual granted scopes; do not claim requested scopes were granted if provider returned fewer.

## 8. Security references

Use current provider documentation and OAuth security best practice from [PROVIDER_REFERENCE.md](PROVIDER_REFERENCE.md). Provider-specific flows differ; never assume all providers implement PKCE, refresh tokens, revocation or token introspection identically.
