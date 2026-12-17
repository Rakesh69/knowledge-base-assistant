export type Role = "admin" | "employee";

export type DocumentStatus = "processing" | "ready" | "failed";

export interface User {
  id: number;
  email: string;
  name: string;
  role: Role;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Category {
  id: number;
  name: string;
  description: string | null;
  document_count: number;
}

export interface CategoryRef {
  id: number;
  name: string;
}

export interface DocumentItem {
  id: number;
  filename: string;
  file_type: string;
  size_bytes: number;
  status: DocumentStatus;
  error: string | null;
  chunk_count: number;
  category: CategoryRef | null;
  uploaded_by: number | null;
  created_at: string;
  updated_at: string;
}

export interface DocumentList {
  items: DocumentItem[];
  total: number;
}

export interface Source {
  chunk_id: number;
  document_id: number;
  filename: string;
  category: string | null;
  chunk_index: number;
  section: string | null;
  page: number | null;
  score: number;
  text: string;
}

export interface AskResponse {
  query_id: number;
  answer: string;
  sources: Source[];
  latency_ms: number;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  pending?: boolean;
  error?: boolean;
}

export interface AdminStats {
  totals: {
    users: number;
    documents: number;
    documents_ready: number;
    documents_processing: number;
    documents_failed: number;
    chunks: number;
    categories: number;
    queries: number;
    queries_last_7_days: number;
    unanswered_queries: number;
    avg_latency_ms: number;
  };
  queries_per_day: { day: string; count: number }[];
  top_questions: { question: string; count: number }[];
  documents_by_category: { category: string; documents: number }[];
  recent_queries: {
    id: number;
    question: string;
    user: string | null;
    source_count: number;
    latency_ms: number;
    created_at: string;
  }[];
  failed_documents: { id: number; filename: string; error: string | null }[];
}
