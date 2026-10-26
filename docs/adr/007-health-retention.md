# ADR-007: Health-data retention and cloud boundaries

## Decision

Document processing requires separate local-processing consent. Raw source files and original filenames are not retained by default. Local export and deletion are available. Ordinary task sync requires its own cloud consent and authenticated session; medication-derived data is excluded from the ordinary task table, and no raw HL7/DICOM content is uploaded by the current UI.

## Alternatives

- Retain every imported document automatically: rejected because it increases health-data exposure.
- Treat authentication as consent: rejected because account access and data-purpose permission are distinct decisions.

## Consequence

Supabase stores only explicitly eligible projections, with RLS and auditable consent records. Any future medication synchronization must use the encrypted payload contract and its own migration and review.
