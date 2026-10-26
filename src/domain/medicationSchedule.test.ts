import { describe, expect, it } from "vitest";
import { proposeMedicationSchedule } from "./medicationSchedule";

describe("medication schedule proposals", () => {
  it("expands an explicit BID course through its explicit duration", () => {
    const proposal = proposeMedicationSchedule({
      startText: "2026-10-26T08:00:00Z",
      endText: "",
      durationText: "2 days",
      frequencyText: "BID"
    });
    expect(proposal.occurrences).toHaveLength(5);
    expect(proposal.occurrences[1]).toBe("2026-10-26T20:00:00.000Z");
  });

  it("does not invent an end date for an unbounded frequency", () => {
    const proposal = proposeMedicationSchedule({
      startText: "202610260800",
      endText: "",
      durationText: "",
      frequencyText: "TID"
    });
    expect(proposal.occurrences).toHaveLength(1);
    expect(proposal.warnings.join(" ")).toMatch(/no end time or duration/i);
  });

  it("rejects malformed or backwards clinical times", () => {
    expect(() => proposeMedicationSchedule({ startText: "bad", endText: "", durationText: "", frequencyText: "QD" })).toThrow(/start time/i);
    expect(() => proposeMedicationSchedule({ startText: "2026-10-27", endText: "2026-10-26", durationText: "", frequencyText: "QD" })).toThrow(/before/i);
  });
});
