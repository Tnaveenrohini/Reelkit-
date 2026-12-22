# Wavi Mini v3: Admin & Editor AI

Separate local copilot at **Admin → Wavi Admin & Editor AI** (`/admin#mini-ai`).
The public Wavi Mini v2 remains unchanged. This is a small supervised intent
classifier with curated workflows, not a general-purpose LLM or autonomous agent.

- Owner: recorded SEO and guide summaries, counts of open bug groups, aggregate
  visitor inbox and download statistics, and a suggested priority based on those
  records. Missing records are identified rather than invented.
- Editor: SEO health, guide inventory, suggested content priorities, SEO metadata
  and guide outlines for seven verified tools. Owner reports, contact data and
  developer actions remain forbidden.
- Draft text is previewable and copyable. No auto-save, publication, moderation,
  external messages, shell execution or role changes. Existing admin and guide
  controls handle those separate actions.
- The server derives the role from the existing session and enforces CSRF,
  endpoint access and rate limiting. The model does not call an outside AI or
  store a chat transcript. It does not expose private visitor names, text or raw
  exception bodies. Questions that it cannot classify receive a helpful refusal.
- Actual Google Search Console metrics remain in Search Console; SEO Health
  scores are last-audit measurements, not rankings.
- Preview branch only. Existing owner Wavi/Developer and public chat remain
  separate and unchanged. Roll back by reverting the v3 commit.
