// Mirrors backend/app/schemas/admin.py and auth.py. Update both together (contract-first).

export type Domain = "motor" | "sensory" | "language" | "social";
export type StepType = "activity" | "check_in" | "milestone_focus";
export type WeekStatusValue = "draft" | "published";

export const DOMAINS: Domain[] = ["motor", "sensory", "language", "social"];
export const STEP_TYPES: StepType[] = ["activity", "check_in", "milestone_focus"];
export const DOMAIN_LABEL: Record<Domain, string> = {
  motor: "Motor",
  sensory: "Sensory & Vision",
  language: "Language & Hearing",
  social: "Social-Emotional",
};
export const STEP_TYPE_LABEL: Record<StepType, string> = {
  activity: "Activity",
  check_in: "Check-in",
  milestone_focus: "Milestone focus",
};
export type AnimationKey =
  | "cuddle" | "face" | "coo" | "contrast" | "tummy" | "sound"
  | "tracking" | "legs" | "mirror" | "song" | "touch" | "smile";
/** Looping illustrations available in the app (mirrors AnimationKey in backend/app/schemas/common.py). */
export const ANIMATION_LABEL: Record<AnimationKey, string> = {
  cuddle: "Cuddle (heartbeat)",
  face: "Face to face",
  coo: "Talking / cooing",
  contrast: "High-contrast shapes",
  tummy: "Tummy time",
  sound: "Rattle / sounds",
  tracking: "Eyes tracking",
  legs: "Bicycle legs",
  mirror: "Mirror",
  song: "Singing",
  touch: "Texture touch",
  smile: "Smiles",
};
export type LocaleCode = "en" | "he" | "ar" | "ru" | "es" | "de" | "fr" | "it" | "nl";
/** Mirrors SUPPORTED in backend/app/i18n/__init__.py. English lives in the main fields. */
export const TRANSLATION_LOCALES: { code: Exclude<LocaleCode, "en">; name: string; rtl: boolean }[] = [
  { code: "he", name: "עברית", rtl: true },
  { code: "ar", name: "العربية", rtl: true },
  { code: "ru", name: "Русский", rtl: false },
  { code: "es", name: "Español", rtl: false },
  { code: "de", name: "Deutsch", rtl: false },
  { code: "fr", name: "Français", rtl: false },
  { code: "it", name: "Italiano", rtl: false },
  { code: "nl", name: "Nederlands", rtl: false },
];
/** { locale: { field: value } } */
export type Translations = Partial<Record<LocaleCode, Record<string, unknown>>>;
export const MIN_WEEK = 0;
export const MAX_WEEK = 52;

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  role: "parent" | "admin";
}

export interface AdminWeekListItem {
  week_number: number;
  title: string;
  is_published: boolean;
  steps_count: number;
  exercises_count: number;
  updated_at: string | null;
}

export interface AdminStep {
  id: number;
  step_order: number;
  title: string;
  description: string;
  step_type: StepType;
  exercise_id: number | null;
  translations?: Translations;
}

/** Step being edited. id is absent for new steps. */
export interface AdminStepIn {
  id?: number | null;
  title: string;
  description: string;
  step_type: StepType;
  exercise_id: number | null;
}

export interface AdminWeekExercise {
  exercise_id: number;
  sort_order: number;
  title: string;
  domain: Domain;
  duration_minutes: number;
  is_free_preview: boolean;
}

export interface AdminWeekDetail {
  week_number: number;
  title: string;
  summary: string;
  parent_guidance: string;
  leap_or_stage_note: string;
  status: WeekStatusValue;
  updated_at: string | null;
  steps: AdminStep[];
  exercises: AdminWeekExercise[];
  milestone_ids_in_range: number[];
  translations?: Translations;
}

export interface AdminWeekUpdate {
  title: string;
  summary: string;
  parent_guidance: string;
  leap_or_stage_note: string;
  status: WeekStatusValue;
}

export interface Exercise {
  id: number;
  title: string;
  short_summary: string;
  instructions_json: string[];
  what_to_watch_for: string;
  duration_minutes: number;
  domain: Domain;
  materials: string[];
  media_url: string | null;
  is_free_preview: boolean;
  animation_key: AnimationKey | null;
  translations?: Translations;
}
export type ExerciseInput = Omit<Exercise, "id" | "translations">;

export interface Milestone {
  id: number;
  title: string;
  description: string;
  domain: Domain;
  typical_week_start: number;
  typical_week_end: number;
  supportive_note: string;
  translations?: Translations;
}
export type MilestoneInput = Omit<Milestone, "id" | "translations">;

export interface UploadUrlResponse {
  upload_url: string;
  public_url: string;
  key: string;
  expires_in: number;
}

export interface DayCount {
  date: string; // ISO date (UTC)
  count: number;
}

export interface LabelCount {
  label: string;
  count: number;
}

/** normal: today's rules. strict: every activity needs an ad, including the first one in weeks 0–10. */
export interface AdSettings {
  ad_level: "normal" | "strict";
}

export interface AdminMetrics {
  registered_parents: number;
  babies_total: number;
  infants_by_week_bucket: { label: string; count: number }[];
  published_weeks: number;
  total_weeks: number;
  completed_exercises: number;
  signups_by_day: DayCount[]; // last 30 days, oldest first
  active_parents_7d: number;
  active_parents_30d: number;
  premium_parents: number;
  subscriptions_by_status: LabelCount[];
  admin_grants: number;
  google_parents: number;
  password_parents: number;
  languages: LabelCount[];
  care_logs_total: number;
  care_logs_7d: number;
  care_logs_by_kind: LabelCount[];
  completed_exercises_7d: number;
  premature_babies: number;
}

// ---------------- parents (backend/app/schemas/admin.py)
export interface AdminParentListItem {
  id: number;
  email: string;
  created_at: string;
  last_active_at: string | null;
  locale: string | null;
  babies: number;
  subscription_status: string;
  has_premium: boolean;
  google: boolean;
}

export interface AdminParentPage {
  total: number;
  items: AdminParentListItem[];
}

export interface AdminParentBaby {
  id: number;
  name: string;
  birth_date: string;
  is_premature: boolean;
  active_week: number | null;
  exercises_done: number;
  care_logs: number;
}

export interface AdminParentDetail {
  id: number;
  email: string;
  role: string;
  created_at: string;
  last_active_at: string | null;
  locale: string | null;
  google: boolean;
  has_password: boolean;
  devices: number;
  babies: AdminParentBaby[];
  subscription_status: string;
  subscription_provider: string | null;
  product_id: string | null;
  expires_at: string | null;
  has_premium: boolean;
}

export interface AdminPremiumGrant {
  days: number;
}

// ---------------- push notifications (backend/app/schemas/notifications.py)
export type DeepLinkRoute = "today" | "roadmap" | "week_detail";
export type DeliveryStatus = "pending" | "sent" | "failed" | "skipped_quiet_hours" | "skipped_disabled";

export interface AdminTestSendRequest {
  user_id?: number; // default: the signed-in admin
  title?: string;
  body?: string;
  route?: DeepLinkRoute;
  baby_id?: number; // required with week_detail
  week_number?: number; // 0..52, required with week_detail
  respect_preferences?: boolean;
}

export interface NotificationDelivery {
  id: number;
  dedup_key: string;
  event_type: string;
  user_id: number;
  baby_id: number | null;
  status: DeliveryStatus;
  fcm_message_id: string | null;
  error_code: string | null;
  payload_json: Record<string, unknown>;
  created_at: string;
  sent_at: string | null;
}

export interface AdminTestSendOut {
  delivery: NotificationDelivery;
  tokens_attempted: number;
  tokens_deactivated: number;
}
