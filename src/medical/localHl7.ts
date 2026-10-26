import type { Confidence, ExtractedMedicationField } from "../domain/models";

export type LocalParseResult = {
  sourceFormat: "hl7" | "dicom" | "json" | "doc" | "docx" | "pdf" | "unknown";
  sourceName: string;
  fields: ExtractedMedicationField[];
  warnings: string[];
  notes?: string[];
  status: "needs_review" | "failed";
};

function blankFields(): ExtractedMedicationField[] {
  return (["drug", "dose", "route", "frequency", "duration", "start", "end"] as const).map((field) => ({
    field,
    originalValue: null,
    normalizedValue: null,
    confidence: "unknown" as Confidence,
    source: "not found"
  }));
}

function component(value: string | undefined, index = 0): string | null {
  const result = value?.split("^")[index]?.trim();
  return result || null;
}

function quantity(amount: string | null | undefined, units: string | null | undefined): string | null {
  const amountValue = amount?.trim() || null;
  const unitValue = component(units ?? undefined) ?? units?.trim() ?? null;
  if (amountValue && unitValue) return `${amountValue} ${unitValue}`;
  return amountValue || unitValue;
}

function setField(fields: ExtractedMedicationField[], name: ExtractedMedicationField["field"], value: string | null | undefined, source: string, confidence: Confidence = "high") {
  const clean = value?.trim();
  if (!clean) return;
  const field = fields.find((candidate) => candidate.field === name);
  if (field) {
    field.originalValue = clean;
    field.normalizedValue = clean;
    field.confidence = confidence;
    field.source = source;
  }
}

export function parseLocalHl7(content: string, sourceName: string): LocalParseResult {
  const fields = blankFields();
  const warnings: string[] = [];
  const lines = content.replaceAll("\r\n", "\n").replaceAll("\r", "\n").split("\n").filter(Boolean);
  if (!lines[0]?.startsWith("MSH")) {
    return { sourceFormat: "hl7", sourceName, fields, warnings: ["Message does not begin with an MSH segment."], status: "failed" };
  }
  const delimiter = lines[0][3] ?? "|";
  const segments = lines.map((line) => line.split(delimiter));
  const first = (name: string) => segments.find((segment) => segment[0] === name);
  for (const segment of segments) {
    if (segment[0] === "RXO") {
      setField(fields, "drug", component(segment[1]) ?? component(segment[1], 1), "RXO-1");
      setField(fields, "dose", quantity(segment[2], segment[3]), "RXO-2/RXO-3");
    }
    if (segment[0] === "RXE") {
      setField(fields, "drug", component(segment[2]) ?? component(segment[2], 1), "RXE-2");
      setField(fields, "dose", quantity(segment[3], segment[4]), "RXE-3/RXE-4");
      setField(fields, "frequency", component(segment[1], 1) ?? segment[1], "RXE-1", "medium");
    }
    if (segment[0] === "RXA") {
      setField(fields, "drug", component(segment[5]) ?? component(segment[5], 1), "RXA-5");
      setField(fields, "dose", quantity(segment[6], segment[7]), "RXA-6/RXA-7");
      setField(fields, "start", segment[3], "RXA-3");
      setField(fields, "end", segment[4], "RXA-4");
    }
  }
  const rxr = first("RXR");
  const tq1 = first("TQ1");
  const orc = first("ORC");
  setField(fields, "route", component(rxr?.[1]), "RXR-1");
  setField(fields, "frequency", tq1?.[3] ?? tq1?.[4], "TQ1-3/TQ1-4", "medium");
  setField(fields, "duration", tq1?.[6], "TQ1-6");
  setField(fields, "start", tq1?.[7], "TQ1-7", "medium");
  setField(fields, "end", tq1?.[8], "TQ1-8", "medium");
  if (!tq1) setField(fields, "frequency", orc?.[7], "ORC-7", "medium");

  const notes = segments.filter((segment) => segment[0] === "OBX").flatMap((segment) => segment[5] ? segment[5].split("~") : []);
  if (notes.length) warnings.push("OBX text is shown as source context and was not interpreted as a dose.");
  if (!fields.some((field) => field.normalizedValue)) warnings.push("No supported medication fields were found.");
  warnings.push("Review every value against the original document before scheduling a reminder.");
  return { sourceFormat: "hl7", sourceName, fields, warnings, notes, status: "needs_review" };
}

export function unsupportedDicom(sourceName: string): LocalParseResult {
  return {
    sourceFormat: "dicom",
    sourceName,
    fields: blankFields(),
    warnings: [
      "DICOM rarely contains medication orders directly.",
      "The browser preview cannot inspect DICOM. Use the packaged parser sidecar for DICOM Structured Reports and encapsulated documents.",
      "No medication values were inferred."
    ],
    status: "failed"
  };
}
