# MarginX delivery roadmap

## Next release · Personal workspaces and administrator activity

**Milestone 8 implemented and tested locally.** Deployment and Milestones 9–15 await approval. The goal is for anyone with a working email address to create a private MarginX workspace. The administrator should be able to answer “Who did what, when, and did it succeed?” without seeing sign-in secrets or the contents of private uploads.

| Entry point | Who uses it | What they can do |
| --- | --- | --- |
| `/demo/` · existing | Visitors | Explore the approved sample, simulate changes and download sample reports without an account |
| `/app/` · proposed | Members | Verify their email, import their own data, run analyses, export reports, manage their account and sign out |
| `/` · existing | Administrator | Keep the existing password and authenticator sign-in, manage the original workspace, review activity and suspend or restore member access |

**Member journey.** Choose **Create account** or **Sign in**, enter an email address, enter the six-digit code from the inbox, then open the workspace. Use one underlying flow. A first successful verification creates the account and its empty workspace together. A returning user goes to the same workspace. Explain this on both entry screens. No member password is collected. Email verification alone can never grant administrator access.

### Delivery sequence

Keep member registration off in production through Milestone 14. Each row is a separate approval checkpoint.

| Milestone | Deliverable | Evidence required to move on |
| --- | --- | --- |
| **8 · Administrator recovery** | [Replace recovery codes](SECURITY.md#replace-administrator-recovery-codes) in administrator Settings. Require an active session, the password and a fresh authenticator code. Display five new codes once. Preserve the enrolled authenticator. | Passed locally with disposable accounts. Cancellation preserved the original set. Confirmation replaced it atomically. The old code failed, a replacement worked once and normal authenticator sign-in still worked. Test logs contained no codes. |
| **9 · Email delivery trial** | Verify a free sender, configure a server-only HTTPS email adapter and build a local fake inbox for tests. Disable message previews and tracking before using real codes. | With permission, deliver test messages to owner-controlled inboxes on two providers. Confirm delivery before expiry, check spam folders and test the paused-service and daily-limit screens. No paid dependency. |
| **10 · Private data boundaries** | Add accounts and workspaces via Alembic. Assign existing snapshots and import history to the original workspace, with a separate public-sample designation. Scope every dataset operation to its workspace. | Rehearse migration and restore on a disposable copy. Reconcile existing data. Two test members can independently upload identical files. Each sees only their own history, analysis and exports. |
| **11 · Email sign-in and sessions** | Add code request, verification, single-use challenges, session expiry, logout and revocation. Record account and authentication events from the first test login. | Test first use, repeat login, concurrent verification, resend, expiry, delivery failure, throttling across restarts and suspended accounts. No duplicate accounts, reusable codes or administrator sessions. |
| **12 · Member application** | Add the public account links, sign-in screens, privacy notice, empty workspace, upload and report flows, account settings and sign-out. Keep all member routes behind the release switch. | Complete the journey on mobile and desktop. Sign out and switch accounts in the same browser. Previous data, selected datasets and pending results disappear. The sample remains accessible. |
| **13 · Administrator activity dashboard** | Add user search, status, last activity, event timeline, date and action filters, CSV export and reversible suspension. Publish the activity coverage list below. | Reconcile a scripted user journey against both the timeline and CSV. Confirm redaction, retention and immediate session revocation on suspension. Record every administrative action, including log exports. |
| **14 · Release rehearsal** | Test the integrated product with synthetic data, exercise backup and restore, set storage and send limits, document recovery and rehearse rollback. | All release checks below pass. The owner reviews the privacy notice, administrator view, free-tier limits and recovery procedure before enabling any member access. |
| **15 · Pilot and public signup** | Start with 3–5 consenting testers and sample files. Review delivery, errors, capacity and activity records for a week. Open signup to everyone after a separate approval. | Verify a real registration, second login, private import, report, deletion and sign-out. Confirm a scheduled backup restores successfully. Publish actual limits and a support contact. |

At each checkpoint, report changed files, tests run, failures, remaining limits and the next recommendation. Update the project record without publishing private operational details. Pause for approval before the next milestone. Deployment is a separate decision from implementation.

### What makes a workspace private

The current [schema](../backend/app/db/schema_v1.py) enforces a single unique dataset digest across the database. The [import preview](../backend/app/datasets/exchange.py) and [loader](../backend/app/datasets/load.py) also search globally. A new account screen alone would leave those checks shared.

1. Introduce a workspace ID on datasets and import runs, including failed runs and history retained after a deletion. Backfill and verify the existing records before enforcing the relationship. Preserve dataset UUIDs, financial views and the sample digest.
2. Replace global digest uniqueness with `(workspace_id, digest)`. Restrict previews, legacy comparisons, lookups and writes to the same workspace. An identical re-upload within one workspace still produces the existing duplicate warning.
3. Resolve the workspace on the server from the authenticated session. Apply it to catalog, history, rows, analytics, scenarios, raw downloads, all report formats and deletion. Return the same missing-resource response for inaccessible and unknown IDs. A member's uploaded file can never become the public sample.
4. Keep the [demo router](../backend/app/guest.py) restricted to the approved original sample. Keep the [administrator session](../backend/app/admin.py) separate. Give the member app its own cookie and API routes. Clear cached responses, browser selection and in-flight requests on identity changes.
5. Keep the loopback development entry point private. Run hosted authorization tests against the full hosted application with two members, a visitor and the administrator.

### Email sign-in within the free budget

Use the existing Render service and Neon database. [Render blocks standard SMTP ports on Free](https://render.com/docs/outbound-connections), so trial [Brevo's HTTPS API](https://developers.brevo.com/docs/send-a-transactional-email). Its [free plan](https://help.brevo.com/hc/en-us/articles/208580669-FAQs-What-are-the-limits-of-the-Free-plan) currently allows 300 email sends per day. Each resend uses another send.

- **Proposed pilot limits.** Start at 200 total sends per provider day, including retries, with a smaller budget for new accounts so returning members retain capacity. Recheck actual account quotas before launch. Pause sending at the limit and explain when to retry. Never auto-upgrade, queue expired codes or bypass verification.
- **Sender check.** Confirm sender approval and inbox placement without buying a domain. Brevo may [replace a free sender domain](https://help.brevo.com/hc/en-us/articles/35852083084178-Domain-setup-for-better-email-deliverability). Verify [message preview storage is off](https://help.brevo.com/hc/en-us/articles/4415743225746-Configure-a-custom-retention-period-for-your-transactional-logs-and-email-previews). Keep the code out of subjects, links, tags and analytics. If the trial fails, keep registration closed and revisit the provider.
- **Code policy.** Generate a random six-digit code. Allow ten minutes, five attempts and a 60-second resend cooldown. Bind the code to the email, purpose and challenge. Store only a keyed digest with the key outside PostgreSQL. Resending invalidates the old code. Consume a valid code atomically. Limit requests by address, network and service in persistent storage. Give the same response for new and existing addresses. Follow [OWASP's OTP guidance](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet).
- **Session policy.** Use a random server-revocable member session with a Secure, HttpOnly, SameSite cookie, server expiry and same-origin checks on changes. Revoke on logout, suspension or account closure. Exclude transient authentication data from backups or invalidate it on restore.

### What the administrator sees

| Event group | Activity shown |
| --- | --- |
| Account and access | Registration, code requested, delivery outcome, verification success or failure, sign-in, sign-out, expiry, suspension, restoration and closure |
| Workspace | Dataset preview, validation outcome, import, duplicate, deletion and raw export |
| Analysis | Dashboard or section opened, analysis requested, scenario calculated, report generated and file served by format |
| Administration | Activity viewed or exported, account status changed, sessions revoked and recovery codes replaced |

Record time in UTC and display it in India time. Include actor, action, object ID, outcome and request ID. Resolve the verified member email for authorized views. Mark unverified attempts separately. A file served by the server does not prove the user saved it. Count anonymous demo usage separately. Avoid recording background fetches as deliberate visits.

Keep a separate, append-only activity history with restricted, scheduled cleanup. Commit changes and their audit records together. Start with a proposed 30-day history and seven days of masked network and coarse browser information for security events. Show users what is collected, why, who can see it, how long it lasts and how to request deletion. Include account closure, backup expiry and deletion after restore in the operating procedure.

Exclude passwords, OTPs, authenticator secrets, recovery codes, session identifiers, keys, raw request bodies, uploaded rows, private report contents and keystrokes. Apply the same exclusions to CSV, errors and provider logs. Restrict audit exports to the administrator and protect CSV cells against spreadsheet formulas. See [OWASP logging guidance](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet).

### Release checklist

- [ ] Run the [existing test suites](TESTING.md), new account and activity tests, and hosted browser checks. Verify the public sample still shows 12,000 orders, INR 19,874,152.00 net sales and INR 4,982,802.66 contribution. Reproduce the INR 167,048 uplift at INR 80 shipping and all 150 existing metric comparisons.
- [ ] Verify each role across every route, including direct downloads, unavailable datasets, account changes and revoked sessions. Check the administrator still requires the existing second factor.
- [ ] Measure database growth, memory during imports and exports, email use and backup size. Set per-member and total upload limits from measured capacity. Review [Neon allowances](https://neon.com/pricing) and [Render Free limits](https://render.com/docs/free). Restrict the pilot to non-sensitive sample data. Free hosting has no guaranteed availability.
- [ ] Restore an encrypted backup into an empty database. Verify ownership, activity retention, administrator access and session invalidation. Review the existing publicly downloadable encrypted backups **before the first pilot registration** because even a sample workspace has a real email address. Prefer private backup storage within the free budget. Document and approve the storage model before proceeding.
- [ ] Rehearse disabling signup, sends and member access independently while keeping the demo and administrator available. Keep the workspace-aware schema and deploy only a compatible build. Older builds that query all datasets are unsafe after member imports.

## Completed portfolio milestones

The local portfolio scope through Milestone 7 is complete. See the [verification record](../PROJECT_CONTEXT.md) and [demonstration guide](PORTFOLIO.md).

| Milestone | Output and exit check |
| --- | --- |
| 0 · Foundation | Inspect host, propose design, test local API liveness and pause for approval |
| 1 · Data | Migrate an isolated PostgreSQL database, generate and validate reproducible synthetic records, reconcile a small fixture |
| 2 · Analytics | Implement financial SQL and Python aggregations, verify filtered groups against order totals |
| 3 · API | Add database sessions, analytical routes, mapped uploads, import history and deletion. Verify rollback and error responses |
| 4 · Interface | Integrate React screens incrementally. Test filtering, accessibility, empty states and displayed KPI parity |
| 5 · Decisions | Deliver ten leakage diagnostics and six scenario controls with comparison. Test expense attribution and unchanged baseline identity |
| 6 · Reporting | Reconcile PDF, XLSX, CSV and Power BI source facts. Document DAX and Desktop setup |
| 7 · QA | Run clean setup, regression and end-to-end checks. Prepare demo, screenshot list, interview notes and limitations |

## Optional follow-up work

1. Extend the [validated Power BI report](POWER_BI_GUIDE.md) to support switching snapshots if recurring analysis is needed.
2. Profile larger datasets before changing the query design. Measure memory, latency and export size with representative filters.
3. Assess licensed real data for cost and return coverage. Validate scenario assumptions with controlled pilots before using projections in planning.
