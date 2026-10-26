import { describe, expect, it } from "vitest";
import { toFhirMedicationRequest } from "./fhirMedication";
import type { MedicationReview, MedicationSchedule } from "../domain/models";

const review: MedicationReview = {
  id: "review-1", sourceFormat: "hl7", sourceName: "HL7 import", status: "confirmed", createdAt: "2026-10-26T00:00:00.000Z", confirmedAt: "2026-10-26T00:01:00.000Z",
  warnings: [], fields: [{ field: "drug", originalValue: "AMOXICILLIN", normalizedValue: "AMOXICILLIN", confidence: "high", source: "RXO-1" }]
};
const schedule: MedicationSchedule = {
  id: "schedule-1", reviewId: "review-1", medicationText: "AMOXICILLIN", doseText: "500 mg", routeText: "PO", frequencyText: "BID", startAt: "2026-10-26T12:00:00.000Z", endAt: "2026-10-28T12:00:00.000Z", disclaimerAcceptedAt: "2026-10-26T00:01:00.000Z", active: true
};

describe("FHIR MedicationRequest export", () => {
  it("exports confirmed text and source provenance without raw documents", () => {
    const resource = toFhirMedicationRequest(review, schedule);
    expect(resource.resourceType).toBe("MedicationRequest");
    expect(resource.medicationCodeableConcept.text).toBe("AMOXICILLIN");
    expect(resource.dosageInstruction[0].doseAndRate?.[0].doseQuantity.value).toBe(500);
    expect(resource.extension.some((item) => item.valueString.includes("RXO-1"))).toBe(true);
    expect(JSON.stringify(resource)).not.toContain("PID");
  });
});
