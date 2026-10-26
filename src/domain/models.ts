export type TaskStatus = "open" | "completed" | "snoozed";
export type Priority = "low" | "normal" | "high";
export type ConsentPurpose =
  | "local_document_processing"
  | "local_document_retention"
  | "cloud_tasks"
  | "cloud_medication_schedules"
  | "cloud_health_data"
  | "diagnostics";

export type MedicationReviewStatus = "needs_review" | "confirmed" | "rejected" | "failed";
export type Confidence = "high" | "medium" | "low" | "unknown";

export type Task = {
  id: string;
  title: string;
  notes: string;
  priority: Priority;
  status: TaskStatus;
  dueAt: string | null;
  source: "manual" | "medication" | "system";
  createdAt: string;
  updatedAt: string;
  snoozedUntil: string | null;
};

export type Reminder = {
  id: string;
  taskId: string;
  scheduledAt: string;
  deliveredAt: string | null;
  completedAt: string | null;
  snoozedUntil: string | null;
};

export type ExtractedMedicationField = {
  field: "drug" | "dose" | "route" | "frequency" | "duration" | "start" | "end" | "active_ingredient" | "instructions" | "prescriber" | "pharmacy";
  originalValue: string | null;
  normalizedValue: string | null;
  confidence: Confidence;
  source: string;
};

export type MedicationReview = {
  id: string;
  sourceFormat: "hl7" | "dicom" | "json" | "doc" | "docx" | "pdf" | "unknown";
  sourceName: string;
  fields: ExtractedMedicationField[];
  warnings: string[];
  status: MedicationReviewStatus;
  createdAt: string;
  confirmedAt: string | null;
};

export type MedicationSchedule = {
  id: string;
  reviewId: string;
  medicationText: string;
  doseText: string;
  routeText: string;
  frequencyText: string;
  startAt: string | null;
  endAt: string | null;
  disclaimerAcceptedAt: string;
  active: boolean;
};

export type ScreenTimeRule = {
  id: string;
  enabled: boolean;
  screenMinutesBeforeBreak: number;
  breakMinutes: number;
  requireAgreement: boolean;
};

export type LockoutSession = {
  id: string;
  startedAt: string;
  endsAt: string;
  agreedAt: string;
  exitedAt: string | null;
  exitReason: "completed" | "emergency_override" | "cancelled" | null;
};

export type ConsentRecord = {
  id: string;
  purpose: ConsentPurpose;
  granted: boolean;
  policyVersion: string;
  recordedAt: string;
  revokedAt: string | null;
};

export type SyncOutboxItem = {
  id: string;
  entityType: "task";
  entityId: string;
  payload: string;
  consentPurpose: "cloud_tasks";
  createdAt: string;
};

export type AppState = {
  tasks: Task[];
  reminders: Reminder[];
  medicationReviews: MedicationReview[];
  medicationSchedules: MedicationSchedule[];
  screenTimeRule: ScreenTimeRule;
  lockoutSessions: LockoutSession[];
  consents: ConsentRecord[];
  syncOutbox: SyncOutboxItem[];
};

export const EMPTY_STATE: AppState = {
  tasks: [],
  reminders: [],
  medicationReviews: [],
  medicationSchedules: [],
  screenTimeRule: {
    id: "default-screen-time-rule",
    enabled: false,
    screenMinutesBeforeBreak: 50,
    breakMinutes: 10,
    requireAgreement: true
  },
  lockoutSessions: [],
  consents: [],
  syncOutbox: []
};

export function id(prefix: string): string {
  // Local stores use text identifiers, while Supabase tables use UUID columns.
  // A plain UUID keeps the same identifier valid at both boundaries.
  void prefix;
  return crypto.randomUUID();
}

export function nowIso(): string {
  return new Date().toISOString();
}
