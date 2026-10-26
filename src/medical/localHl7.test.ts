import { describe, expect, it } from "vitest";
import { parseLocalHl7 } from "./localHl7";

describe("browser HL7 fallback", () => {
  it("uses RXE amount and units, not dosage form", () => {
    const result = parseLocalHl7(
      "MSH|^~\\&|S|F|R|A|1||RDE^O11|1|P|2.5\rRXE|^BID|AMOXICILLIN^Amoxicillin|500|mg|TAB",
      "inline"
    );
    const dose = result.fields.find((field) => field.field === "dose");
    expect(dose?.normalizedValue).toBe("500 mg");
    expect(dose?.source).toBe("RXE-3/RXE-4");
  });
});
