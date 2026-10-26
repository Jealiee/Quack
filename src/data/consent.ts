import { id, nowIso, type ConsentPurpose, type ConsentRecord } from "../domain/models";
import { localStore } from "./localStore";

export const CONSENT_POLICY_VERSION = "2026-10-26.v1";

export const CONSENT_LABELS: Record<ConsentPurpose, { title: string; description: string }> = {
  local_document_processing: {
    title: "Process documents locally",
    description: "Allow Quack to inspect selected HL7 or DICOM content on this device."
  },
  local_document_retention: {
    title: "Retain source documents",
    description: "Keep imported source files locally for later review. Disabled by default."
  },
  cloud_tasks: {
    title: "Sync ordinary tasks",
    description: "Sync non-health tasks to your Supabase account."
  },
  cloud_medication_schedules: {
    title: "Sync medication schedules",
    description: "Sync confirmed medication reminders. This may reveal health information."
  },
  cloud_health_data: {
    title: "Sync health-derived data",
    description: "Sync extracted health-related review data. Disabled by default."
  },
  diagnostics: {
    title: "Share diagnostics",
    description: "Share non-content technical diagnostics to improve reliability."
  }
};

export function activeConsent(purpose: ConsentPurpose): ConsentRecord | undefined {
  return localStore.snapshot().consents
    .filter((record) => record.purpose === purpose && record.granted && !record.revokedAt)
    .sort((a, b) => b.recordedAt.localeCompare(a.recordedAt))[0];
}

export function setConsent(purpose: ConsentPurpose, granted: boolean): void {
  const timestamp = nowIso();
  localStore.update((state) => {
    if (!granted) {
      state.consents
        .filter((record) => record.purpose === purpose && record.granted && !record.revokedAt)
        .forEach((record) => { record.revokedAt = timestamp; });
      if (purpose === "cloud_tasks") state.syncOutbox = [];
    }
    state.consents.push({
      id: id("consent"),
      purpose,
      granted,
      policyVersion: CONSENT_POLICY_VERSION,
      recordedAt: timestamp,
      revokedAt: granted ? null : timestamp
    });
  });
}

export function hasActiveConsent(purpose: ConsentPurpose): boolean {
  return Boolean(activeConsent(purpose));
}
