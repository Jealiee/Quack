import type { MedicationReview, MedicationSchedule } from "../domain/models";

export type FhirMedicationRequest = {
  resourceType: "MedicationRequest";
  status: "active";
  intent: "order";
  medicationCodeableConcept: { text: string };
  authoredOn: string;
  dosageInstruction: [{
    text: string;
    route?: { text: string };
    doseAndRate?: [{ doseQuantity: { value?: number; unit: string; valueText?: string } }];
    timing?: { code: { text: string }; boundsPeriod?: { start?: string; end?: string } };
  }];
  extension: Array<{ url: string; valueString: string }>;
};

function quantity(value: string): { value?: number; unit: string; valueText?: string } {
  const match = /^(\d+(?:\.\d+)?)\s+(.+)$/.exec(value.trim());
  if (!match) return { unit: value, valueText: value };
  return { value: Number(match[1]), unit: match[2] };
}

export function toFhirMedicationRequest(review: MedicationReview, schedule: MedicationSchedule): FhirMedicationRequest {
  const sourceExtensions = review.fields
    .filter((field) => field.normalizedValue)
    .map((field) => ({ url: `https://quack.local/fhir/provenance/${field.field}`, valueString: `${field.normalizedValue} [${field.source}; confidence=${field.confidence}]` }));
  const instruction: FhirMedicationRequest["dosageInstruction"][number] = {
    text: `${schedule.doseText}; ${schedule.frequencyText}${schedule.routeText ? `; route ${schedule.routeText}` : ""}`,
    doseAndRate: [{ doseQuantity: quantity(schedule.doseText) }],
    timing: { code: { text: schedule.frequencyText }, boundsPeriod: { start: schedule.startAt ?? undefined, end: schedule.endAt ?? undefined } }
  };
  if (schedule.routeText) instruction.route = { text: schedule.routeText };
  return {
    resourceType: "MedicationRequest",
    status: "active",
    intent: "order",
    medicationCodeableConcept: { text: schedule.medicationText },
    authoredOn: review.createdAt,
    dosageInstruction: [instruction],
    extension: [{ url: "https://quack.local/fhir/provenance/review-id", valueString: review.id }, ...sourceExtensions]
  };
}

export function downloadFhirMedicationRequest(review: MedicationReview, schedule: MedicationSchedule): void {
  const blob = new Blob([JSON.stringify(toFhirMedicationRequest(review, schedule), null, 2)], { type: "application/fhir+json" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "quack-medication-request.json";
  anchor.click();
  URL.revokeObjectURL(url);
}
