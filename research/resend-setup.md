# Resend setup, DNS, limits, unsubscribe and bounce handling

Research for issue #12 (map #10). Fetched 2026-12-11 from first-party docs. Items marked **Not confirmed** were not stated on the page fetched; verify in the Resend dashboard before building.

## Summary

- Send from a dedicated subdomain (e.g. `mail.cardboardparty.gg`), verified in Resend. Resend shows the exact DNS records in the dashboard; add them, then add DMARC.
- Free tier is 100 emails/day and 3,000/month. Fine for confirmations; announcements to a large event could hit the 100/day cap. Pro is $20/mo for 50,000.
- Use plain `requests` (already a dependency) or the `resend` SDK; both fit `gcp_secrets.get_secret('RESEND_API_KEY')`.
- Bounces and complaints auto-suppress at Resend. A webhook is optional but useful to mirror suppressions into our own opt-out state.
- Registration confirmations are transactional. Announcements are the bulk/marketing-style mail: include `List-Unsubscribe` + `List-Unsubscribe-Post` and a body link, and honour opt-outs.

## 1. Domain and DNS

- Resend recommends sending from subdomains rather than the root domain, to isolate reputation. Each subdomain is added and verified separately. [Domains](https://resend.com/docs/dashboard/domains/introduction)
- If only a subdomain is verified, the `from` address must be on that subdomain, otherwise the API returns 403 domain mismatch. [Add a domain](https://resend.com/docs/add-a-domain.md)
- Records Resend asks for: DKIM and SPF as `TXT`, plus an `MX` or `CNAME` record. The Return-Path defaults to subdomain `send` (e.g. `send.<your-domain>`) and can be renamed. Exact names and values are shown on the domain's Records tab and must be copied exactly. For CNAME records do not proxy (Cloudflare orange cloud off). [Add a domain](https://resend.com/docs/add-a-domain.md), [Custom return path](https://resend.com/docs/dashboard/domains/custom-return-path)
- Verification usually takes about 15 minutes, up to 72 hours for propagation; use "Restart verification" after that. [Add a domain](https://resend.com/docs/add-a-domain.md)
- DMARC: add after verification. Suggested start: `_dmarc.<domain>  TXT  v=DMARC1; p=none; rua=mailto:<address>;`, tightening to `quarantine` then `reject` once mail passes. [DMARC](https://resend.com/docs/dashboard/domains/dmarc)
- Optional per-domain: sending region, enforced TLS, open/click tracking (suggested off for transactional). [Domains](https://resend.com/docs/dashboard/domains/introduction)
- **Not confirmed:** exact record names/values (DKIM selector, SPF include), and where cardboardparty.gg DNS is hosted. Check the DNS host and whether it proxies.

## 2. Limits vs volume

| | Free | Pro |
|---|---|---|
| Price | $0 | $20/mo (50k) or $35/mo (100k) |
| Monthly | 3,000 | 50,000 / 100,000 |
| Daily | 100 (UTC day) | none |
| Domains | 3 | 10 |
| Webhook endpoints | 1 | 5 |
| Overage | none | $0.90 per 1,000 if enabled |

Sources: [Pricing](https://resend.com/pricing), [Quotas and limits](https://resend.com/docs/knowledge-base/account-quotas-and-limits).

- API rate limit: 10 requests/second per team, no burst, 429 over limit. Batch API: up to 100 emails per call, counted as one request.
- Each To/CC/BCC recipient counts as one email toward quota.
- Account health: bounce rate must stay under 4%, spam rate under 0.08%.
- Data retention 30 days.
- Implication: an announcement to more than 100 recipients in a day exceeds the free daily cap (**not confirmed:** whether excess is rejected or queued). Expected volume is not stated in the issue; if any announcement can reach 100+ players, plan on Pro ($20/mo) or spread sends across days.

## 3. API key and Secret Manager

- The SDK uses whatever is assigned to `resend.api_key`; docs example reads env var `RESEND_API_KEY`. [Python](https://resend.com/docs/send-with-python)
- Fits existing `gcp_secrets.get_secret(name)` (env var first, then Secret Manager, `@lru_cache`d): store `RESEND_API_KEY` (and `RESEND_WEBHOOK_SECRET` if a webhook is built) in both `cardboard-party` and `cardboard-party-staging`; a new version needs a redeploy. Staging should have its own key and ideally its own subdomain. Add rows to the CLAUDE.md secrets table when built.
- **Not confirmed:** sending-only key scoping (not on the pages fetched).

## 4. Python SDK vs plain HTTP

- SDK: `pip install resend`; `resend.Emails.send(params)` with `from`, `to`, `subject`, `html`, optional `headers` dict. Idempotency via a second argument `{"idempotency_key": "<event-type>/<entity-id>"}`, max 256 chars, expires after 24h. [Python](https://resend.com/docs/send-with-python)
- Plain HTTP: `requests` is already in `requirements.txt`, so a POST to Resend's REST API with a Bearer key avoids a new dependency (REST endpoint shape was not fetched here; confirm in the API reference).
- Webhook verification: docs show only JavaScript (`resend.webhooks.verify` or `svix`); no Python example. Use `svix` (documented manual path) or implement the Svix HMAC check.
- Lazy recommendation: plain `requests` for sending; add `svix` only if the webhook is built.

## 5. Bounces and complaints

- Events: `email.bounced` (permanent rejection), `email.complained`, `email.delivery_delayed`, `email.failed`, `email.suppressed`, plus `suppression.added` / `suppression.removed`. [Event types](https://resend.com/docs/webhooks/event-types)
- Resend automatically suppresses addresses after a hard bounce or complaint; suppression is team-wide across domains. Gmail/Google Workspace may not emit complaint events. Removal is manual (dashboard/API). [Suppression list](https://resend.com/docs/dashboard/emails/suppression-list)
- Bounce payload: `type: "email.bounced"`, `data` has `email_id`, `to`, `subject`, `tags`, and `bounce.{type,subType,message}` (e.g. Permanent / Suppressed). [Bounced](https://resend.com/docs/webhooks/emails/bounced)
- Verification: headers `svix-id`, `svix-timestamp`, `svix-signature`; signing secret from the webhook details page; verify against the raw request body (Flask: `request.get_data()`). [Verify](https://resend.com/docs/webhooks/verify-webhooks-requests)
- Retries: exponential backoff, 8 attempts (immediate, 5s, 5m, 30m, 2h, 5h, 10h, 10h); a persistently failing endpoint is auto-disabled and the team emailed. Success criteria and timeout not stated. Make the handler idempotent. [Retries](https://resend.com/docs/webhooks/retries-and-replays)
- Minimum viable: rely on Resend's auto-suppression and skip the webhook. Add one endpoint only if we want to flip a per-user email opt-out on complaint/hard bounce.

## 6. Unsubscribe and bulk-sender rules

- Resend does not manage unsubscribes for transactional mail: add the headers and handle opt-outs ourselves. Put `List-Unsubscribe: <https://...>` and `List-Unsubscribe-Post: List-Unsubscribe=One-Click` in the `headers` param. The URL must accept POST (return 200/202); GET shows a normal page; stop sending within 48 hours. [Unsubscribe headers](https://resend.com/docs/dashboard/emails/add-unsubscribe-to-transactional-emails)
- Gmail: all senders need SPF or DKIM, TLS, spam rate under 0.30%. Bulk senders (5,000+/day to Gmail) also need SPF and DKIM, DMARC (policy may be `none`) with alignment, one-click unsubscribe (RFC 8058) plus a visible body link for marketing/subscribed mail, and a spam-rate target under 0.10%. [Google sender guidelines](https://support.google.com/a/answer/81126)
- Yahoo: bulk senders need SPF and DKIM, DMARC at least `p=none` and passing with alignment, working one-click List-Unsubscribe for marketing mail, a body link, unsubscribes honoured within 2 days, spam rate under 0.3%. No numeric bulk threshold on the page. [Yahoo sender best practices](https://senders.yahooinc.com/best-practices/)
- Implication: we will be nowhere near 5,000/day, so the bulk rules are not binding, but SPF/DKIM/DMARC is cheap and the unsubscribe header matches our opt-in announcement design. Keep confirmations purely transactional.

## Open questions for the owner

1. Subdomain name (suggest `mail.cardboardparty.gg`) and a staging counterpart.
2. Who hosts cardboardparty.gg DNS; any proxying to disable.
3. Largest expected announcement size (decides Free vs Pro).
4. Whether bounces/complaints must feed app opt-out state (webhook) or Resend suppression alone is enough.
5. Exact DNS record values: read from the Resend dashboard when the domain is created.
