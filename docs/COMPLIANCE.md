# Legal compliance

Enforced by the `compliance` agent (Sonnet review + Haiku pre-screen) and
recorded in the `compliance_checks` table. **Fail-closed:** an ad variant cannot
be published unless its `compliance_state = 'approved'`; anything other than an
explicit `pass` blocks it.

This document is an engineering checklist, not legal advice. Confirm specifics
with a qualified advisor for your jurisdictions and product mix.

## Scope

| Rule set | What the agent checks |
|----------|------------------------|
| **EU VAT / OSS / IOSS** | Correct VAT treatment for cross-border B2C EU sales; One-Stop-Shop (OSS) for intra-EU distance sales; Import One-Stop-Shop (IOSS) for imports ≤ €150 (relevant to AliExpress/AutoDS dropshipping). Prices and invoices must reflect the right VAT. |
| **GPSR** (General Product Safety Regulation) | Product safety information, responsible economic operator in the EU, safety warnings, traceability. Applies to own-stock and dropshipped goods sold into the EU. |
| **GDPR** | Lawful basis for any personal-data processing; data minimisation; no PII stored in memory/notes; retention limits; honouring data-subject rights. |
| **Ad policy** | Channel ad policies (Meta/Google/TikTok), no misleading claims, no prohibited categories, honest pricing/availability. |

## Sourcing & creative rules (carried from prior requirements)

- **Official APIs only.** No scraping of marketplaces or competitors.
- **No copying competitor creatives.** Vision is used for *inspiration* only;
  generated imagery/video must be original (`image_gen` MCP).
- All external/marketplace/competitor data is treated as untrusted input
  (see `docs/GUARDRAILS.md` §3).

## Flow

```
content → Haiku pre_screen (cheap reject) → Sonnet review per dimension
        → verdict {pass|fail|needs_review} → compliance_checks
        → only 'pass' sets ad_variant.compliance_state='approved'
```

`needs_review` routes to a human via the n8n/HITL surface before anything goes live.
