# Wavi Repair v4

Owner-only error triage in Admin → Wavi Admin & Editor AI → Wavi Repair Lab.
53 authored examples train a small local classifier. It distinguishes visitor
input, external sources, browser integrations, startup, admin configuration,
possible application defects and uncertain cases. Fresh allowlisted browser
defects can send a fixed, sanitized brief to the existing Wavi Developer
review-only workflow; the owner must deliberately start a proposal. No raw
visitor data, stack traces, URL parameters, credentials or logged instructions
are forwarded. No errors are marked fixed or deleted.

The owner permits automatic publishing of verified safe repairs. The new
**Wavi Safe Repair** GitHub workflow has precisely one deterministic recipe:
restore the creator-startup guard previously approved in PR #97, only if its
unique exact original context is present. It runs on relevant main pushes or
owner dispatch, performs complete Python/JS tests in a read-only job, and only
then reapplies the exact recipe in a separate write job and pushes without force.
No-op, unknown source, failing tests or a changed branch prevent publication.
It cannot edit auth, privacy, credentials, roles, ads, monetization, or arbitrary
files. It never executes or publishes a model-generated patch. Production
deployment success must still be verified separately.

The current public/creator.js already contains the guard, so the check should
be a no-op. Admin HTTP 503 needs deployment-specific verification; it is not
permission to change login environment variables. Other historical logs require
reproduction; legitimate invalid or unavailable media do not justify bypasses.
