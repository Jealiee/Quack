export type MedicationScheduleInput = {
  startText: string;
  endText: string;
  durationText: string;
  frequencyText: string;
  now?: number;
};

export type MedicationScheduleProposal = {
  startAt: string;
  endAt: string | null;
  occurrences: string[];
  warnings: string[];
};

function parseDate(value: string): number | null {
  const text = value.trim();
  if (!text) return null;
  const iso = Date.parse(text);
  if (!Number.isNaN(iso)) return iso;

  const match = /^(\d{4})(\d{2})(\d{2})(\d{2})?(\d{2})?(\d{2})?(?:([+-])(\d{2})(\d{2}))?$/.exec(text);
  if (!match) return null;
  const [, year, month, day, hour = "00", minute = "00", second = "00", sign, offsetHour, offsetMinute] = match;
  const utc = Date.UTC(Number(year), Number(month) - 1, Number(day), Number(hour), Number(minute), Number(second));
  if (!sign) return utc;
  const offset = (Number(offsetHour) * 60 + Number(offsetMinute)) * 60_000;
  return sign === "+" ? utc - offset : utc + offset;
}

function parseDuration(value: string): number | null {
  const match = /^(\d+(?:\.\d+)?)\s*(minutes?|m|hours?|h|days?|d|weeks?|w)$/i.exec(value.trim());
  if (!match) return null;
  const amount = Number(match[1]);
  const unit = match[2].toLowerCase();
  const multiplier = unit.startsWith("m") ? 60_000 : unit.startsWith("h") ? 3_600_000 : unit.startsWith("d") ? 86_400_000 : 604_800_000;
  return amount * multiplier;
}

function parseCadence(value: string): number | null {
  const text = value.trim().toLowerCase();
  if (/^(once|stat|now|one[- ]?time)$/.test(text)) return null;
  if (/^(qd|daily|once daily|every day)$/.test(text)) return 86_400_000;
  if (/^(bid|twice daily|2x daily)$/.test(text)) return 43_200_000;
  if (/^(tid|three times daily|3x daily)$/.test(text)) return 28_800_000;
  if (/^(qid|four times daily|4x daily)$/.test(text)) return 21_600_000;
  if (/^(weekly|once weekly)$/.test(text)) return 604_800_000;
  const every = /^(?:every|q)\s*(\d+(?:\.\d+)?)\s*(minutes?|m|hours?|h|days?|d|weeks?|w)$/i.exec(text);
  if (every) return parseDuration(`${every[1]} ${every[2]}`);
  return null;
}

export function proposeMedicationSchedule(input: MedicationScheduleInput): MedicationScheduleProposal {
  const warnings: string[] = [];
  const now = input.now ?? Date.now();
  const start = parseDate(input.startText) ?? now;
  if (!input.startText.trim()) warnings.push("Start time was not present; the first reminder begins now after your confirmation.");
  else if (parseDate(input.startText) === null) throw new Error("The start time could not be understood. Edit it using an ISO or HL7 timestamp.");

  let end = parseDate(input.endText);
  if (input.endText.trim() && end === null) throw new Error("The end time could not be understood. Edit it using an ISO or HL7 timestamp.");
  if (!end && input.durationText.trim()) {
    const duration = parseDuration(input.durationText);
    if (duration === null) throw new Error("The duration could not be understood; no repeated reminders were created.");
    end = start + duration;
  }
  if (end !== null && end < start) throw new Error("The end time is before the start time.");

  const cadence = parseCadence(input.frequencyText);
  const occurrences: string[] = [new Date(start).toISOString()];
  if (cadence && end !== null) {
    const maximumOccurrences = 366;
    for (let timestamp = start + cadence; timestamp <= end && occurrences.length < maximumOccurrences; timestamp += cadence) {
      occurrences.push(new Date(timestamp).toISOString());
    }
    if (occurrences.length === maximumOccurrences && start + cadence <= end) warnings.push("The proposed reminder list was capped at 366 occurrences for safety.");
  } else if (cadence && end === null) {
    warnings.push("The frequency was recognized, but no end time or duration was supplied; only the first reminder was created.");
  } else if (!cadence && !/^(once|stat|now|one[- ]?time)$/i.test(input.frequencyText.trim())) {
    warnings.push("The frequency was not recognized as a safe interval; only the first reminder was created.");
  }
  return { startAt: new Date(start).toISOString(), endAt: end === null ? null : new Date(end).toISOString(), occurrences, warnings };
}
