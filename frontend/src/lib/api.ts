import { Platform } from "react-native";
import { File as ExpoFSFile, Paths } from "expo-file-system";
import * as Sharing from "expo-sharing";
import * as Linking from "expo-linking";
import { getItemSync, removeItemSync, setItemSync } from "./storage";
import type {
  AdminTelemetryResponse,
  AnswerEvaluation,
  BillingPlan,
  ChatMessage,
  College,
  Conversation,
  Course,
  DocumentItem,
  DocumentShare,
  ExamMode,
  ExamPattern,
  ExportJob,
  Flashcard,
  FlashcardSet,
  GeneratedNote,
  IngestionArtifactsResponse,
  IngestionDocument,
  IngestionJob,
  PaginatedResponse,
  PrivacySummary,
  QuestionPaper,
  Regulation,
  Semester,
  Subject,
  Unit,
  University,
  UsageSummaryResponse,
  User,
} from "../types";

const DEFAULT_PRODUCTION_API_BASE = "https://examate-api-p95d.onrender.com/api";

function resolveApiBase(): string {
  const envUrl = process.env.EXPO_PUBLIC_API_BASE_URL;
  if (envUrl && envUrl.trim()) {
    const clean = envUrl.trim().replace(/\/$/, "");
    return clean.endsWith("/api") ? clean : `${clean}/api`;
  }
  const isDev = typeof __DEV__ !== "undefined" ? __DEV__ : false;
  if (Platform.OS === "web" && typeof window !== "undefined") {
    const host = window.location.hostname;
    const port = window.location.port;
    if (host.endsWith(".onrender.com")) {
      return DEFAULT_PRODUCTION_API_BASE;
    }
    // Behind Nginx (port 80/443 or empty) on self-hosted docker, use relative /api proxy
    if (!port || port === "80" || port === "443") {
      return "/api";
    }
    return isDev ? `${window.location.protocol}//${host}:8000/api` : DEFAULT_PRODUCTION_API_BASE;
  }
  if (!isDev) {
    return DEFAULT_PRODUCTION_API_BASE;
  }
  if (Platform.OS === "android") {
    return "http://10.0.2.2:8000/api";
  }
  return "http://127.0.0.1:8000/api";
}

export const API_BASE = resolveApiBase();

const ACCESS_KEY = "exammate_access_token";
const REFRESH_KEY = "exammate_refresh_token";
const DEVICE_FP_KEY = "exammate_device_fp";

export type UploadFilePayload =
  | File
  | {
      uri: string;
      name: string;
      type?: string;
      file?: File;
    };

export function getDeviceFingerprint(): string {
  let fp = getItemSync(DEVICE_FP_KEY);
  if (!fp) {
    const rand = Math.random().toString(36).slice(2, 10);
    fp = `fp_${Date.now().toString(36)}_${rand}`;
    setItemSync(DEVICE_FP_KEY, fp);
  }
  return fp;
}

export function getAccessToken(): string | null {
  return getItemSync(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  return getItemSync(REFRESH_KEY);
}

export function setTokens(access: string, refresh: string) {
  setItemSync(ACCESS_KEY, access);
  setItemSync(REFRESH_KEY, refresh);
}

export function clearTokens() {
  removeItemSync(ACCESS_KEY);
  removeItemSync(REFRESH_KEY);
  clearApiCache();
}

const DEFAULT_TIMEOUT_MS = 45000;
const LONG_TIMEOUT_MS = 90000;

interface CacheEntry {
  value: unknown;
  expiresAt: number;
}

const readCache = new Map<string, CacheEntry>();
const inflightReads = new Map<string, Promise<unknown>>();

export function clearApiCache(prefix?: string): void {
  if (!prefix) {
    readCache.clear();
    inflightReads.clear();
    return;
  }
  for (const key of Array.from(readCache.keys())) {
    if (key.startsWith(prefix)) readCache.delete(key);
  }
  for (const key of Array.from(inflightReads.keys())) {
    if (key.startsWith(prefix)) inflightReads.delete(key);
  }
}

function getCacheTtlMs(path: string): number {
  if (path.startsWith("/academics/") || path.startsWith("/billing/plans/")) {
    return 300000; // 5 minutes for syllabus & plans catalog
  }
  return 15000; // 15 seconds for live user workspace data
}

export function peekApiCache<T>(path: string): T | null {
  const entry = readCache.get(path);
  if (!entry) return null;
  if (Date.now() > entry.expiresAt) return null;
  return entry.value as T;
}

export function peekApiList<T>(path: string): T[] | null {
  const raw = peekApiCache<T[] | PaginatedResponse<T>>(path);
  if (!raw) return null;
  return unwrapList(raw);
}

function invalidateForMutation(path: string): void {
  if (path.startsWith("/documents/")) {
    clearApiCache("/documents/");
    clearApiCache("/gateway/usage/");
  } else if (path.startsWith("/chat/")) {
    clearApiCache("/chat/");
    clearApiCache("/gateway/usage/");
  } else if (path.startsWith("/generators/")) {
    clearApiCache("/generators/");
    clearApiCache("/gateway/usage/");
  } else if (path.startsWith("/exports/")) {
    clearApiCache("/exports/");
    clearApiCache("/gateway/usage/");
  } else if (path.startsWith("/ingestion/")) {
    clearApiCache("/ingestion/");
    clearApiCache("/documents/");
  } else if (path.startsWith("/billing/")) {
    clearApiCache("/gateway/usage/");
    clearApiCache("/billing/");
  } else if (path.startsWith("/auth/")) {
    clearApiCache("/auth/profile/");
  }
}

function isLongOperation(path: string, method: string, body: unknown): boolean {
  if (typeof FormData !== "undefined" && body instanceof FormData) return true;
  if (method !== "GET" && (path.includes("/generators/") || path.includes("/exports/") || path.includes("/ocr/") || path.includes("/messages/") || path.includes("/stream/"))) {
    return true;
  }
  return false;
}

let refreshPromise: Promise<string | null> | null = null;

async function refreshAccessToken(): Promise<string | null> {
  const refresh = getRefreshToken();
  if (!refresh) return null;
  if (refreshPromise) return refreshPromise;

  refreshPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/refresh/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Device-Fingerprint": getDeviceFingerprint(),
        },
        body: JSON.stringify({ refresh }),
      });
      if (!res.ok) {
        clearTokens();
        return null;
      }
      const data = await res.json();
      setTokens(data.access, data.refresh || refresh);
      return data.access as string;
    } catch {
      clearTokens();
      return null;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

export class ApiError extends Error {
  status: number;
  data: Record<string, unknown>;
  constructor(message: string, status: number, data: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

async function executeApiFetch<T>(
  path: string,
  options: RequestInit = {},
  retry = true
): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const token = getAccessToken();
  const headers: Record<string, string> = {
    "X-Device-Fingerprint": getDeviceFingerprint(),
    ...(options.headers as Record<string, string>),
  };

  const isFormData =
    typeof FormData !== "undefined" && options.body instanceof FormData;
  if (!isFormData && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const timeoutMs = isLongOperation(path, method, options.body)
    ? LONG_TIMEOUT_MS
    : DEFAULT_TIMEOUT_MS;
  const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
  const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      signal: options.signal ?? controller?.signal,
    });
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new ApiError("The server took too long to respond. Please try again.", 408);
    }
    throw new ApiError("Could not reach ExamAte servers. Check your connection.", 0);
  } finally {
    if (timer) clearTimeout(timer);
  }

  if (res.status === 401 && retry && getRefreshToken()) {
    const newAccess = await refreshAccessToken();
    if (newAccess) {
      return executeApiFetch<T>(path, options, false);
    }
  }

  if (res.status === 204) {
    return {} as T;
  }

  const text = await res.text();
  let data: Record<string, unknown> = {};
  try {
    data = text ? JSON.parse(text) : {};
  } catch {
    data = { detail: text || "Unexpected server response" };
  }

  if (!res.ok) {
    let fieldMessage = "";
    if (!data.detail && !data.error) {
      const entries = Object.entries(data);
      if (entries.length > 0) {
        const [field, val] = entries[0];
        const firstMsg = Array.isArray(val) ? val[0] : val;
        if (typeof firstMsg === "string") {
          fieldMessage =
            field === "non_field_errors" ? firstMsg : `${field}: ${firstMsg}`;
        }
      }
    }
    const message =
      (data.detail as string) ||
      (data.error as string) ||
      fieldMessage ||
      `Request failed (${res.status})`;
    throw new ApiError(message, res.status, data);
  }

  return data as T;
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  retry = true
): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  if (method !== "GET") {
    const result = await executeApiFetch<T>(path, options, retry);
    invalidateForMutation(path);
    return result;
  }

  const cached = peekApiCache<T>(path);
  if (cached !== null) {
    return cached;
  }

  const existing = inflightReads.get(path);
  if (existing) {
    return existing as Promise<T>;
  }

  const req = executeApiFetch<T>(path, options, retry)
    .then((data) => {
      readCache.set(path, {
        value: data,
        expiresAt: Date.now() + getCacheTtlMs(path),
      });
      return data;
    })
    .finally(() => {
      inflightReads.delete(path);
    });

  inflightReads.set(path, req);
  return req;
}

function unwrapList<T>(res: T[] | PaginatedResponse<T>): T[] {
  return Array.isArray(res) ? res : res.results || [];
}

async function triggerBrowserDownload(blob: Blob, filename: string): Promise<void> {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.style.display = "none";
  document.body.appendChild(a);
  a.click();
  setTimeout(() => {
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  }, 150);
}

async function downloadAuthenticatedFile(url: string, filename: string): Promise<void> {
  const token = getAccessToken();
  const headers: Record<string, string> = {
    "X-Device-Fingerprint": getDeviceFingerprint(),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
  };

  if (Platform.OS === "web") {
    const res = await fetch(url, { headers });
    if (!res.ok) {
      let msg = "Download failed";
      try {
        const err = await res.json();
        msg = err.detail || msg;
      } catch {
        // ignore parse failure
      }
      throw new Error(msg);
    }
    const blob = await res.blob();
    await triggerBrowserDownload(blob, filename);
    return;
  }

  const safeName = filename.replace(/[^a-zA-Z0-9._-]/g, "_");
  const destination = new ExpoFSFile(Paths.cache, safeName);
  const downloaded = await ExpoFSFile.downloadFileAsync(url, destination, {
    headers,
    idempotent: true,
  });

  if (await Sharing.isAvailableAsync()) {
    await Sharing.shareAsync(downloaded.uri, {
      mimeType: safeName.endsWith(".pdf") ? "application/pdf" : undefined,
      dialogTitle: filename,
    });
  } else {
    await Linking.openURL(downloaded.uri);
  }
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    apiFetch<{
      user: User;
      access?: string;
      refresh?: string;
      tokens?: { access: string; refresh: string };
    }>("/auth/login/", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    confirm_password: string;
    university?: string | null;
    regulation?: string | null;
    college?: string | null;
    college_name: string;
    course?: string | null;
    current_semester?: string | null;
    enrollment_id?: string;
    dpdp_consent_accepted: boolean;
    is_adult_attested: boolean;
    privacy_notice_version?: string;
  }) =>
    apiFetch<{
      user: User;
      access?: string;
      refresh?: string;
      tokens?: { access: string; refresh: string };
      dev_verification_token?: string;
    }>("/auth/register/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  logout: async () => {
    const refresh = getRefreshToken();
    try {
      if (refresh) {
        await apiFetch("/auth/logout/", {
          method: "POST",
          body: JSON.stringify({ refresh }),
        });
      }
    } finally {
      clearTokens();
    }
  },

  verifyEmail: (token: string) =>
    apiFetch<{ detail: string; is_email_verified?: boolean }>("/auth/verify-email/", {
      method: "POST",
      body: JSON.stringify({ token }),
    }),

  resendVerification: () =>
    apiFetch<{ detail: string; dev_verification_token?: string; is_email_verified?: boolean }>(
      "/auth/resend-verification/",
      { method: "POST" }
    ),

  getProfile: () => apiFetch<User>("/auth/profile/"),

  updateProfile: (payload: Record<string, unknown>) =>
    apiFetch<User>("/auth/profile/", {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  changePassword: (payload: {
    old_password: string;
    new_password: string;
    confirm_password: string;
  }) =>
    apiFetch<{ detail: string }>("/auth/change-password/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getPrivacySummary: () => apiFetch<PrivacySummary>("/auth/privacy-summary/"),

  deleteAccount: (password: string) =>
    apiFetch<{ detail: string }>("/auth/account/", {
      method: "DELETE",
      body: JSON.stringify({ password }),
    }),

  // Academics
  getUniversities: async () =>
    unwrapList(await apiFetch<University[] | PaginatedResponse<University>>("/academics/universities/")),

  getRegulations: async (universityId?: string) => {
    const qs = universityId ? `?university=${universityId}` : "";
    return unwrapList(await apiFetch<Regulation[] | PaginatedResponse<Regulation>>(`/academics/regulations/${qs}`));
  },

  getColleges: async (universityId?: string) => {
    const qs = universityId ? `?university=${universityId}` : "";
    return unwrapList(await apiFetch<College[] | PaginatedResponse<College>>(`/academics/colleges/${qs}`));
  },

  getCourses: async (universityId?: string, regulationId?: string) => {
    const params = new URLSearchParams();
    if (universityId) params.set("university", universityId);
    if (regulationId) params.set("regulation", regulationId);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return unwrapList(await apiFetch<Course[] | PaginatedResponse<Course>>(`/academics/courses/${qs}`));
  },

  getSemesters: async (courseId?: string) => {
    const qs = courseId ? `?course=${courseId}` : "";
    return unwrapList(await apiFetch<Semester[] | PaginatedResponse<Semester>>(`/academics/semesters/${qs}`));
  },

  getSubjects: async (params?: { semester?: string; course?: string; search?: string }) => {
    const search = new URLSearchParams();
    if (params?.semester) search.set("semester", params.semester);
    if (params?.course) search.set("course", params.course);
    if (params?.search) search.set("search", params.search);
    const qs = search.toString() ? `?${search.toString()}` : "";
    return unwrapList(await apiFetch<Subject[] | PaginatedResponse<Subject>>(`/academics/subjects/${qs}`));
  },

  getSubjectDetail: (id: string) => apiFetch<Subject>(`/academics/subjects/${id}/`),

  getUnits: async (subjectId?: string) => {
    const qs = subjectId ? `?subject=${subjectId}` : "";
    return unwrapList(await apiFetch<Unit[] | PaginatedResponse<Unit>>(`/academics/units/${qs}`));
  },

  getExamPatterns: async (universityId?: string, regulationId?: string) => {
    const params = new URLSearchParams();
    if (universityId) params.set("university", universityId);
    if (regulationId) params.set("regulation", regulationId);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return unwrapList(await apiFetch<ExamPattern[] | PaginatedResponse<ExamPattern>>(`/academics/exam-patterns/${qs}`));
  },

  // Documents
  getDocuments: async (params?: { search?: string; category?: string; subject?: string }) => {
    const search = new URLSearchParams();
    if (params?.search) search.set("search", params.search);
    if (params?.category) search.set("category", params.category);
    if (params?.subject) search.set("subject", params.subject);
    const qs = search.toString() ? `?${search.toString()}` : "";
    return unwrapList(await apiFetch<DocumentItem[] | PaginatedResponse<DocumentItem>>(`/documents/${qs}`));
  },

  getSharedDocuments: async () =>
    unwrapList(await apiFetch<DocumentItem[] | PaginatedResponse<DocumentItem>>("/documents/shared/")),

  uploadDocument: async (
    file: UploadFilePayload,
    metadata: {
      document_category: string;
      course?: string;
      semester?: string;
      subject?: string;
      description?: string;
      group_share_approved?: boolean;
      rights_attested?: boolean;
    }
  ) => {
    const formData = new FormData();
    if (typeof File !== "undefined" && file instanceof File) {
      formData.append("file", file);
    } else if ("file" in file && file.file) {
      formData.append("file", file.file);
    } else if ("uri" in file) {
      if (Platform.OS === "web") {
        const res = await fetch(file.uri);
        const blob = await res.blob();
        formData.append("file", blob, file.name);
      } else {
        formData.append("file", {
          uri: file.uri,
          name: file.name,
          type: file.type || "application/pdf",
        } as unknown as Blob);
      }
    }

    formData.append("document_category", metadata.document_category);
    if (metadata.course) formData.append("course", metadata.course);
    if (metadata.semester) formData.append("semester", metadata.semester);
    if (metadata.subject) formData.append("subject", metadata.subject);
    if (metadata.description) formData.append("description", metadata.description);
    formData.append("group_share_approved", String(Boolean(metadata.group_share_approved)));
    formData.append("rights_attested", String(metadata.rights_attested ?? true));

    return apiFetch<DocumentItem>("/documents/", {
      method: "POST",
      body: formData,
    });
  },

  deleteDocument: (id: string) =>
    apiFetch(`/documents/${id}/`, { method: "DELETE" }),

  getDocumentStatus: (id: string) =>
    apiFetch<{
      id: string;
      processing_status: DocumentItem["processing_status"];
      processing_progress: number;
      extraction_status: string;
      page_count: number;
      chunk_count: number;
      processing_error: string;
      ocr_applied?: boolean;
      ocr_pages_processed?: number;
    }>(`/documents/${id}/status/`),

  reprocessDocument: (id: string) =>
    apiFetch<{ detail: string; document: DocumentItem }>(`/documents/${id}/reprocess/`, {
      method: "POST",
    }),

  ocrDocument: (id: string) =>
    apiFetch<{ detail: string; ocr_pages_processed?: number; chunk_count?: number }>(
      `/documents/${id}/ocr/`,
      { method: "POST" }
    ),

  getDocumentShares: (id: string) => apiFetch<DocumentShare[]>(`/documents/${id}/share/`),

  shareDocument: (id: string, emails: string[], note?: string) =>
    apiFetch<{ shared_with: string[]; not_found: string[]; share_count: number }>(
      `/documents/${id}/share/`,
      {
        method: "POST",
        body: JSON.stringify({ emails, note }),
      }
    ),

  revokeDocumentShare: (id: string, email: string) =>
    apiFetch<{ detail: string }>(`/documents/${id}/revoke/`, {
      method: "POST",
      body: JSON.stringify({ email }),
    }),

  downloadDocument: (id: string, filename: string) =>
    downloadAuthenticatedFile(`${API_BASE}/documents/${id}/download/`, filename),

  // Chat
  getConversations: async () =>
    unwrapList(await apiFetch<Conversation[] | PaginatedResponse<Conversation>>("/chat/conversations/")),

  createConversation: (payload: {
    title?: string;
    subject?: string | null;
    selected_document_ids?: string[];
  }) =>
    apiFetch<Conversation>("/chat/conversations/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateConversation: (id: string, payload: Partial<Conversation>) =>
    apiFetch<Conversation>(`/chat/conversations/${id}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteConversation: (id: string) =>
    apiFetch(`/chat/conversations/${id}/`, { method: "DELETE" }),

  getMessages: (conversationId: string) =>
    apiFetch<ChatMessage[]>(`/chat/conversations/${conversationId}/messages/`),

  sendMessage: (
    conversationId: string,
    payload: {
      prompt: string;
      mode?: ExamMode;
      subject_id?: string | null;
      selected_document_ids?: string[];
      student_answer?: string;
      max_marks?: number;
    }
  ) =>
    apiFetch<{ user_message: ChatMessage; assistant_message: ChatMessage }>(
      `/chat/conversations/${conversationId}/messages/`,
      {
        method: "POST",
        body: JSON.stringify({
          content: payload.prompt,
          mode: payload.mode || "normal",
          subject_id: payload.subject_id || null,
          document_ids: payload.selected_document_ids || null,
          extra_params: payload.student_answer
            ? {
                student_answer: payload.student_answer,
                max_marks: payload.max_marks || 10,
              }
            : {},
        }),
      }
    ),

  streamMessage: async (
    conversationId: string,
    payload: {
      prompt: string;
      mode?: ExamMode;
      subject_id?: string | null;
      selected_document_ids?: string[];
    },
    handlers: {
      onToken: (token: string) => void;
      onDone: (data: {
        user_message: ChatMessage;
        assistant_message: ChatMessage;
        model_used?: string;
        provider_slug?: string;
      }) => void;
      onError?: (msg: string) => void;
    }
  ) => {
    const startStreamRequest = async (retry = true): Promise<Response> => {
      const token = getAccessToken();
      const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
      const timer = controller ? setTimeout(() => controller.abort(), LONG_TIMEOUT_MS) : null;

      let res: Response;
      try {
        res = await fetch(`${API_BASE}/chat/conversations/${conversationId}/stream/`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Device-Fingerprint": getDeviceFingerprint(),
            ...(token ? { Authorization: `Bearer ${token}` } : {}),
          },
          body: JSON.stringify({
            content: payload.prompt,
            mode: payload.mode || "normal",
            subject_id: payload.subject_id || null,
            document_ids: payload.selected_document_ids || null,
          }),
          signal: controller?.signal,
        });
      } catch (err) {
        if (timer) clearTimeout(timer);
        const msg =
          err instanceof Error && err.name === "AbortError"
            ? "The assistant took too long to respond. Please try again."
            : "Could not reach ExamAte servers. Check your connection.";
        handlers.onError?.(msg);
        throw new ApiError(msg, 408);
      }
      if (timer) clearTimeout(timer);

      if (res.status === 401 && retry && getRefreshToken()) {
        const newAccess = await refreshAccessToken();
        if (newAccess) {
          return startStreamRequest(false);
        }
      }
      return res;
    };

    const res = await startStreamRequest(true);
    if (!res.ok) {
      const errText = await res.text();
      let cleanMsg = errText || "Streaming failed";
      try {
        const parsedErr = JSON.parse(errText);
        cleanMsg = parsedErr.detail || parsedErr.error || cleanMsg;
      } catch {
        // plain text error
      }
      handlers.onError?.(cleanMsg);
      throw new ApiError(cleanMsg, res.status);
    }
    invalidateForMutation("/chat/");

    let doneReceived = false;
    const processSseChunk = (chunk: string) => {
      const lines = chunk.replace(/\r\n/g, "\n").split("\n");
      const eventLine = lines.find((l) => l.startsWith("event: "));
      const dataLine = lines.find((l) => l.startsWith("data: "));
      if (!eventLine || !dataLine) return;
      const eventName = eventLine.replace("event: ", "").trim();
      const parsed = JSON.parse(dataLine.replace("data: ", ""));
      if (eventName === "token") {
        const piece = parsed.delta ?? parsed.text;
        if (piece) handlers.onToken(piece);
      } else if (eventName === "error") {
        const errMsg = parsed.detail || "Unable to complete response";
        handlers.onError?.(errMsg);
        throw new Error(errMsg);
      } else if (eventName === "done") {
        doneReceived = true;
        handlers.onDone(parsed);
      }
    };

    const reader = res.body?.getReader?.();
    if (!reader) {
      const fullText = await res.text();
      for (const chunk of fullText.replace(/\r\n/g, "\n").split("\n\n")) {
        processSseChunk(chunk);
      }
      if (!doneReceived) {
        const msg = "The response ended unexpectedly. Please try again.";
        handlers.onError?.(msg);
        throw new ApiError(msg, 502);
      }
      return;
    }

    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.replace(/\r\n/g, "\n").split("\n\n");
      buffer = parts.pop() || "";
      for (const chunk of parts) {
        processSseChunk(chunk);
      }
    }
    if (buffer.trim()) {
      processSseChunk(buffer);
    }
    if (!doneReceived) {
      const msg = "The response ended unexpectedly. Please try again.";
      handlers.onError?.(msg);
      throw new ApiError(msg, 502);
    }
  },

  // AI Gateway & Usage
  getUsageSummary: () => apiFetch<UsageSummaryResponse>("/gateway/usage/"),

  getAdminTelemetry: () => apiFetch<AdminTelemetryResponse>("/gateway/admin/overview/"),

  adminProviderAction: (slug: string, action: "enable" | "disable" | "reset_circuit" | "reset_budget") =>
    apiFetch<{ detail: string }>(`/gateway/admin/providers/${slug}/action/`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),

  // Structured Generators
  getQuestionPapers: async () =>
    unwrapList(await apiFetch<QuestionPaper[] | PaginatedResponse<QuestionPaper>>("/generators/question-papers/")),

  generateQuestionPaper: (payload: {
    subject_id?: string | null;
    exam_pattern_id?: string | null;
    blueprint_id?: string;
    title?: string;
    difficulty?: "easy" | "medium" | "hard" | "university";
    selected_document_ids?: string[];
  }) =>
    apiFetch<QuestionPaper>("/generators/question-papers/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteQuestionPaper: (id: string) =>
    apiFetch(`/generators/question-papers/${id}/`, { method: "DELETE" }),

  getNotes: async () =>
    unwrapList(await apiFetch<GeneratedNote[] | PaginatedResponse<GeneratedNote>>("/generators/notes/")),

  generateNotes: (payload: {
    subject_id?: string | null;
    unit_id?: string | null;
    topic?: string;
    selected_document_ids?: string[];
  }) =>
    apiFetch<GeneratedNote>("/generators/notes/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteNote: (id: string) =>
    apiFetch(`/generators/notes/${id}/`, { method: "DELETE" }),

  getFlashcardSets: async () =>
    unwrapList(await apiFetch<FlashcardSet[] | PaginatedResponse<FlashcardSet>>("/generators/flashcards/")),

  generateFlashcards: (payload: {
    subject_id?: string | null;
    topic?: string;
    count?: number;
    selected_document_ids?: string[];
  }) =>
    apiFetch<FlashcardSet>("/generators/flashcards/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteFlashcardSet: (id: string) =>
    apiFetch(`/generators/flashcards/${id}/`, { method: "DELETE" }),

  toggleFlashcardMastered: (cardId: string, mastered: boolean) =>
    apiFetch<Flashcard>(`/generators/flashcards/cards/${cardId}/mastered/`, {
      method: "PATCH",
      body: JSON.stringify({ mastered }),
    }),

  getEvaluations: async () =>
    unwrapList(await apiFetch<AnswerEvaluation[] | PaginatedResponse<AnswerEvaluation>>("/generators/evaluations/")),

  evaluateAnswer: (payload: {
    subject_id?: string | null;
    question: string;
    student_answer: string;
    max_marks?: number;
    selected_document_ids?: string[];
  }) =>
    apiFetch<AnswerEvaluation>("/generators/evaluations/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Printable PDF Exports
  getExports: async () =>
    unwrapList(await apiFetch<ExportJob[] | PaginatedResponse<ExportJob>>("/exports/")),

  createExport: (payload: {
    export_type: "question_paper" | "answer_key" | "revision_notes";
    question_paper?: string | null;
    generated_note?: string | null;
    title?: string;
  }) =>
    apiFetch<ExportJob>("/exports/", {
      method: "POST",
      body: JSON.stringify({
        export_type: payload.export_type,
        question_paper_id: payload.question_paper || null,
        generated_note_id: payload.generated_note || null,
        title: payload.title,
      }),
    }),

  deleteExport: (id: string) =>
    apiFetch(`/exports/${id}/`, { method: "DELETE" }),

  downloadExport: (id: string, filename: string) =>
    downloadAuthenticatedFile(`${API_BASE}/exports/${id}/download/`, filename),

  // Billing
  getPlans: async () =>
    unwrapList(await apiFetch<BillingPlan[] | PaginatedResponse<BillingPlan>>("/billing/plans/")),

  checkoutPlan: (planSlug: string) =>
    apiFetch<{ detail: string; order_id: string; plan: BillingPlan; usage: Record<string, unknown> }>(
      "/billing/checkout/",
      {
        method: "POST",
        body: JSON.stringify({ plan_slug: planSlug }),
      }
    ),

  // Structured Docling PDF Ingestion
  getIngestionDocuments: async () =>
    unwrapList(
      await apiFetch<IngestionDocument[] | PaginatedResponse<IngestionDocument>>(
        "/ingestion/documents/"
      )
    ),

  uploadIngestionDocument: async (payload: {
    file: UploadFilePayload;
    title?: string;
    profile?: "balanced" | "digital_pdf_fast" | "scanned_pdf";
    retain_source_pdf?: boolean;
  }) => {
    const fd = new FormData();
    if (Platform.OS === "web" && "file" in payload.file && payload.file.file) {
      fd.append("file", payload.file.file);
    } else if (typeof File !== "undefined" && payload.file instanceof File) {
      fd.append("file", payload.file);
    } else {
      fd.append("file", payload.file as unknown as Blob);
    }
    if (payload.title) fd.append("title", payload.title);
    if (payload.profile) fd.append("profile", payload.profile);
    if (payload.retain_source_pdf !== undefined) {
      fd.append("retain_source_pdf", String(payload.retain_source_pdf));
    }
    return apiFetch<{
      document: IngestionDocument;
      job: IngestionJob;
      status_url: string;
      document_url: string;
    }>("/ingestion/documents/", {
      method: "POST",
      body: fd,
    });
  },

  importIngestionUrl: (payload: {
    url: string;
    title?: string;
    profile?: "balanced" | "digital_pdf_fast" | "scanned_pdf";
    license_name?: string;
    rights_status?: string;
    visibility?: string;
  }) =>
    apiFetch<{
      document: IngestionDocument;
      job: IngestionJob;
      status_url: string;
      document_url: string;
    }>("/ingestion/import-url/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getIngestionJob: (jobId: string) =>
    apiFetch<IngestionJob>(`/ingestion/jobs/${jobId}/`),

  getIngestionArtifacts: (documentId: string) =>
    apiFetch<IngestionArtifactsResponse>(`/ingestion/documents/${documentId}/artifacts/`),

  reprocessIngestionDocument: (
    documentId: string,
    payload: { profile?: "balanced" | "digital_pdf_fast" | "scanned_pdf" } = {}
  ) =>
    apiFetch<{ job: IngestionJob; status_url: string }>(
      `/ingestion/documents/${documentId}/reprocess/`,
      {
        method: "POST",
        body: JSON.stringify({ ...payload, force: true }),
      }
    ),

  deleteIngestionDocument: (documentId: string) =>
    apiFetch(`/ingestion/documents/${documentId}/`, { method: "DELETE" }),

  downloadIngestionArtifact: (documentId: string, versionId: string, kind: "json" | "markdown" | "chunks" | "manifest" | "zip", filename: string) =>
    downloadAuthenticatedFile(
      `${API_BASE}/ingestion/documents/${documentId}/artifacts/?version_id=${encodeURIComponent(versionId)}&download=${kind}`,
      filename
    ),

  fetchAuthenticatedImageUri: async (relativeUrl: string): Promise<string | null> => {
    const token = getAccessToken();
    const fullUrl = relativeUrl.startsWith("http")
      ? relativeUrl
      : `${API_BASE.replace(/\/api$/, "")}${relativeUrl}`;
    if (Platform.OS !== "web") {
      return fullUrl;
    }
    const res = await fetch(fullUrl, {
      headers: {
        "X-Device-Fingerprint": getDeviceFingerprint(),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
    });
    if (!res.ok) return null;
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },
};
