import type {
  AdminStats,
  AskResponse,
  AuthResponse,
  Category,
  DocumentItem,
  DocumentList,
  Source,
  User,
} from "./types";

const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
const TOKEN_KEY = "kb_token";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status = 0) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getToken() {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null) {
  if (typeof window === "undefined") return;
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function readError(res: Response) {
  try {
    const body = (await res.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) {
      return body.detail
        .map((item) =>
          typeof item === "object" && item && "msg" in item ? String(item.msg) : "Invalid request",
        )
        .join("; ");
    }
  } catch {
    /* ignore */
  }
  return `Request failed (${res.status})`;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let res: Response;
  try {
    res = await fetch(`${API_URL}/api${path}`, { ...init, headers });
  } catch {
    throw new ApiError(`Can't reach the API at ${API_URL}. Is the backend running?`);
  }

  if (!res.ok) throw new ApiError(await readError(res), res.status);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

export const api = {
  login: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  register: (email: string, name: string, password: string) =>
    request<AuthResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, name, password }),
    }),

  me: () => request<User>("/auth/me"),

  listCategories: () => request<Category[]>("/categories"),

  createCategory: (name: string, description?: string) =>
    request<Category>("/categories", {
      method: "POST",
      body: JSON.stringify({ name, description: description || null }),
    }),

  deleteCategory: (id: number) => request<void>(`/categories/${id}`, { method: "DELETE" }),

  listDocuments: (params?: { category_id?: number; status?: string; q?: string }) => {
    const qs = new URLSearchParams();
    if (params?.category_id != null) qs.set("category_id", String(params.category_id));
    if (params?.status) qs.set("status", params.status);
    if (params?.q) qs.set("q", params.q);
    const suffix = qs.toString() ? `?${qs}` : "";
    return request<DocumentList>(`/documents${suffix}`);
  },

  uploadDocument: (file: File, categoryId?: number | null) => {
    const body = new FormData();
    body.append("file", file);
    if (categoryId != null) body.append("category_id", String(categoryId));
    return request<DocumentItem>("/documents", { method: "POST", body });
  },

  deleteDocument: (id: number) => request<void>(`/documents/${id}`, { method: "DELETE" }),

  reindexDocument: (id: number) =>
    request<DocumentItem>(`/documents/${id}/reindex`, { method: "POST" }),

  ask: (question: string, categoryId?: number | null) =>
    request<AskResponse>("/ask", {
      method: "POST",
      body: JSON.stringify({
        question,
        category_id: categoryId ?? null,
      }),
    }),

  search: (q: string, categoryId?: number | null) => {
    const qs = new URLSearchParams({ q });
    if (categoryId != null) qs.set("category_id", String(categoryId));
    return request<{ query: string; results: Source[] }>(`/search?${qs}`);
  },

  adminStats: () => request<AdminStats>("/admin/stats"),
};

