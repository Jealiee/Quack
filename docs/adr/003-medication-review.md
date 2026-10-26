# ADR-003: Never schedule directly from parsed medical input

## Decision

Parser output is a review draft containing original values, normalized values, source locations, confidence, and warnings. A schedule can only be created after the user edits/reviews the draft and accepts the reminder disclaimer.

## Consequences

Incomplete documents remain incomplete. The app must show “could not determine” instead of trying to calculate a dose or infer a clinical instruction.
