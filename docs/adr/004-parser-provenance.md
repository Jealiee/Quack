# ADR-004: Local parser provenance and uncertainty

## Decision

Parse HL7 and supported DICOM content locally through the Python service. Return every medication field with its source segment or tag, confidence, original value, normalized value, and warnings. Missing or ambiguous values remain empty and are displayed as `could not determine`.

## Alternatives

- Send documents to a hosted healthcare parser: rejected because raw health data would leave the device.
- Infer medication values from free text: rejected because reminders must not guess clinical instructions.

## Consequence

The review UI must remain in the flow before any schedule is created. DICOM support is intentionally conservative because medication orders are uncommon in ordinary DICOM objects.
