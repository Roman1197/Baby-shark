// Typed client for the FastAPI admin endpoints. All network access goes through request().
import type {
  AdminMetrics,
  AdSettings,
  AdminParentDetail,
  AdminParentPage,
  AdminPremiumGrant,
  AdminStepIn,
  AdminTestSendOut,
  AdminTestSendRequest,
  AdminWeekDetail,
  AdminWeekListItem,
  AdminWeekUpdate,
  Exercise,
  ExerciseInput,
  Milestone,
  MilestoneInput,
  LocaleCode,
  TokenPair,
  UploadUrlResponse,
} from "./types";

const BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";
const ACCESS = "bs_admin_access";
const REFRESH = "bs_admin_refresh";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export const tokens = {
  get access() {
    return typeof window === "undefined" ? null : localStorage.getItem(ACCESS);
  },
  get refresh() {
    return typeof window === "undefined" ? null : localStorage.getItem(REFRESH);
  },
  set(pair: TokenPair) {
    localStorage.setItem(ACCESS, pair.access_token);
    localStorage.setItem(REFRESH, pair.refresh_token);
  },
  clear() {
    localStorage.removeItem(ACCESS);
    localStorage.removeItem(REFRESH);
  },
};

async function parseError(res: Response): Promise<string> {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) return body.detail.map((d: { msg: string }) => d.msg).join("; ");
  } catch {
    /* non-JSON body */
  }
  return `Request failed (${res.status})`;
}

async function tryRefresh(): Promise<boolean> {
  const rt = tokens.refresh;
  if (!rt) return false;
  const res = await fetch(`${BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: rt }),
  });
  if (!res.ok) return false;
  tokens.set(await res.json());
  return true;
}

async function request<T>(method: string, path: string, body?: unknown, retry = true): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers: {
        "Content-Type": "application/json",
        ...(tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check your connection and that the API is running.");
  }
  if (res.status === 401 && retry && (await tryRefresh())) return request<T>(method, path, body, false);
  if (res.status === 401) {
    tokens.clear();
    if (typeof window !== "undefined" && !location.pathname.startsWith("/login")) location.href = "/login";
  }
  if (!res.ok) throw new ApiError(res.status, await parseError(res));
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export const api = {
  login: (email: string, password: string) => request<TokenPair>("POST", "/auth/login", { email, password }, false),

  listWeeks: () => request<AdminWeekListItem[]>("GET", "/admin/weeks"),
  getWeek: (n: number) => request<AdminWeekDetail>("GET", `/admin/weeks/${n}`),
  updateWeek: (n: number, body: AdminWeekUpdate) => request<AdminWeekDetail>("PUT", `/admin/weeks/${n}`, body),
  replaceSteps: (n: number, steps: AdminStepIn[]) =>
    request<AdminWeekDetail>("PUT", `/admin/weeks/${n}/steps`, { steps }),
  replaceWeekExercises: (n: number, exercise_ids: number[]) =>
    request<AdminWeekDetail>("PUT", `/admin/weeks/${n}/exercises`, { exercise_ids }),

  listExercises: () => request<Exercise[]>("GET", "/admin/exercises"),
  createExercise: (body: ExerciseInput) => request<Exercise>("POST", "/admin/exercises", body),
  updateExercise: (id: number, body: Partial<ExerciseInput>) => request<Exercise>("PATCH", `/admin/exercises/${id}`, body),
  deleteExercise: (id: number) => request<void>("DELETE", `/admin/exercises/${id}`),

  listMilestones: () => request<Milestone[]>("GET", "/admin/milestones"),
  createMilestone: (body: MilestoneInput) => request<Milestone>("POST", "/admin/milestones", body),
  updateMilestone: (id: number, body: Partial<MilestoneInput>) =>
    request<Milestone>("PATCH", `/admin/milestones/${id}`, body),

  uploadUrl: (filename: string, content_type: string) =>
    request<UploadUrlResponse>("POST", "/admin/media/upload-url", { filename, content_type }),

  metrics: () => request<AdminMetrics>("GET", "/admin/metrics"),
  getAdSettings: () => request<AdSettings>("GET", "/admin/settings/ads"),
  setAdSettings: (body: AdSettings) => request<AdSettings>("PUT", "/admin/settings/ads", body),

  listParents: (q: string, offset = 0, limit = 50) =>
    request<AdminParentPage>("GET", `/admin/parents?q=${encodeURIComponent(q)}&offset=${offset}&limit=${limit}`),
  getParent: (id: number) => request<AdminParentDetail>("GET", `/admin/parents/${id}`),
  grantPremium: (id: number, body: AdminPremiumGrant) =>
    request<AdminParentDetail>("POST", `/admin/parents/${id}/premium`, body),
  revokePremium: (id: number) => request<AdminParentDetail>("DELETE", `/admin/parents/${id}/premium`),
  deleteParent: (id: number) => request<void>("DELETE", `/admin/parents/${id}`),

  translateExercise: (id: number, locale: LocaleCode, body: Record<string, unknown>) =>
    request<Exercise>("PUT", `/admin/exercises/${id}/translations/${locale}`, body),
  translateMilestone: (id: number, locale: LocaleCode, body: Record<string, unknown>) =>
    request<Milestone>("PUT", `/admin/milestones/${id}/translations/${locale}`, body),
  translateWeek: (n: number, locale: LocaleCode, body: Record<string, unknown>) =>
    request<AdminWeekDetail>("PUT", `/admin/weeks/${n}/translations/${locale}`, body),
  notificationsTestSend: (body: AdminTestSendRequest) =>
    request<AdminTestSendOut>("POST", "/admin/notifications/test-send", body),
};
