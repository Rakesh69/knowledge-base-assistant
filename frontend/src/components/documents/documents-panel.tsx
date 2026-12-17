"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { useAuth } from "@/context/auth";
import { useToast } from "@/context/toast";
import { ApiError, api } from "@/lib/api";
import type { Category, DocumentItem } from "@/lib/types";
import { cn } from "@/lib/cn";

function formatBytes(n: number) {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

function StatusPill({ status }: { status: DocumentItem["status"] }) {
  return (
    <span
      className={cn(
        "rounded-full px-2 py-0.5 text-[11px] font-medium capitalize",
        status === "ready" &&
          "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
        status === "processing" &&
          "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
        status === "failed" && "bg-red-100 text-red-800 dark:bg-red-950 dark:text-red-300",
      )}
    >
      {status}
    </span>
  );
}

export function DocumentsPanel() {
  const { user } = useAuth();
  const notify = useToast();
  const isAdmin = user?.role === "admin";

  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [categoryId, setCategoryId] = useState<number | "">("");
  const [q, setQ] = useState("");
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadCategory, setUploadCategory] = useState<number | "">("");
  const fileRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const [list, cats] = await Promise.all([
        api.listDocuments({
          category_id: categoryId === "" ? undefined : categoryId,
          q: q.trim() || undefined,
        }),
        api.listCategories(),
      ]);
      setDocs(list.items);
      setCategories(cats);
    } catch (err) {
      notify(err instanceof ApiError ? err.message : "Could not load documents", "error");
    } finally {
      setLoading(false);
    }
  }, [categoryId, q, notify]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [list, cats] = await Promise.all([
          api.listDocuments({
            category_id: categoryId === "" ? undefined : categoryId,
            q: q.trim() || undefined,
          }),
          api.listCategories(),
        ]);
        if (cancelled) return;
        setDocs(list.items);
        setCategories(cats);
      } catch (err) {
        if (!cancelled) {
          notify(err instanceof ApiError ? err.message : "Could not load documents", "error");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [categoryId, q, notify]);

  // poll while anything is still indexing
  useEffect(() => {
    if (!docs.some((d) => d.status === "processing")) return;
    const t = window.setInterval(() => void refresh(), 2500);
    return () => window.clearInterval(t);
  }, [docs, refresh]);

  async function uploadFiles(files: FileList | File[]) {
    if (!isAdmin) return;
    const list = [...files];
    if (!list.length) return;
    setUploading(true);
    try {
      for (const file of list) {
        await api.uploadDocument(file, uploadCategory === "" ? null : uploadCategory);
        notify(`Queued ${file.name}`, "success");
      }
      await refresh();
    } catch (err) {
      notify(err instanceof ApiError ? err.message : "Upload failed", "error");
    } finally {
      setUploading(false);
    }
  }

  async function removeDoc(doc: DocumentItem) {
    if (!confirm(`Delete “${doc.filename}”?`)) return;
    try {
      await api.deleteDocument(doc.id);
      notify("Document removed", "success");
      await refresh();
    } catch (err) {
      notify(err instanceof ApiError ? err.message : "Delete failed", "error");
    }
  }

  async function reindex(doc: DocumentItem) {
    try {
      await api.reindexDocument(doc.id);
      notify(`Re-indexing ${doc.filename}`, "info");
      await refresh();
    } catch (err) {
      notify(err instanceof ApiError ? err.message : "Reindex failed", "error");
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-4 p-3 sm:p-5">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-lg font-semibold sm:text-xl">Documents</h1>
          <p className="text-sm text-zinc-500">Upload, filter, and manage the knowledge base.</p>
        </div>
        {isAdmin && (
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={uploadCategory}
              onChange={(e) => setUploadCategory(e.target.value ? Number(e.target.value) : "")}
              className="rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-sm dark:border-zinc-700 dark:bg-zinc-900"
            >
              <option value="">No category</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={uploading}
              onClick={() => fileRef.current?.click()}
              className="rounded-lg bg-zinc-900 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
            >
              {uploading ? "Uploading…" : "Upload"}
            </button>
            <input
              ref={fileRef}
              type="file"
              multiple
              hidden
              accept=".pdf,.docx,.txt,.md,.markdown"
              onChange={(e) => {
                if (e.target.files) void uploadFiles(e.target.files);
                e.target.value = "";
              }}
            />
          </div>
        )}
      </div>

      {isAdmin && (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            void uploadFiles(e.dataTransfer.files);
          }}
          className={cn(
            "hidden rounded-xl border-2 border-dashed px-4 py-6 text-center text-sm text-zinc-500 sm:block",
            dragOver
              ? "border-zinc-900 bg-zinc-100 dark:border-zinc-100 dark:bg-zinc-900"
              : "border-zinc-300 dark:border-zinc-700",
          )}
        >
          Drop PDF, DOCX, TXT or Markdown here
        </div>
      )}

      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Filter by filename…"
          className="flex-1 rounded-lg border border-zinc-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
        />
        <select
          value={categoryId}
          onChange={(e) => setCategoryId(e.target.value ? Number(e.target.value) : "")}
          className="rounded-lg border border-zinc-200 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
        >
          <option value="">All categories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name} ({c.document_count})
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <p className="text-sm text-zinc-500">Loading…</p>
      ) : docs.length === 0 ? (
        <p className="rounded-xl border border-dashed border-zinc-300 px-4 py-10 text-center text-sm text-zinc-500 dark:border-zinc-700">
          No documents yet{isAdmin ? " — upload a few to get started." : "."}
        </p>
      ) : (
        <>
          {/* mobile cards */}
          <ul className="space-y-2 md:hidden">
            {docs.map((doc) => (
              <li
                key={doc.id}
                className="rounded-xl border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-zinc-950"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate font-medium">{doc.filename}</p>
                    <p className="mt-1 text-xs text-zinc-500">
                      {doc.file_type.toUpperCase()} · {formatBytes(doc.size_bytes)} ·{" "}
                      {doc.chunk_count} chunks
                      {doc.category ? ` · ${doc.category.name}` : ""}
                    </p>
                  </div>
                  <StatusPill status={doc.status} />
                </div>
                {doc.error && <p className="mt-2 text-xs text-red-600">{doc.error}</p>}
                {isAdmin && (
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      onClick={() => void reindex(doc)}
                      className="rounded-md border border-zinc-200 px-2 py-1 text-xs dark:border-zinc-700"
                    >
                      Reindex
                    </button>
                    <button
                      type="button"
                      onClick={() => void removeDoc(doc)}
                      className="rounded-md border border-red-200 px-2 py-1 text-xs text-red-600 dark:border-red-900"
                    >
                      Delete
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>

          {/* desktop table */}
          <div className="hidden overflow-x-auto rounded-xl border border-zinc-200 dark:border-zinc-800 md:block">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="bg-zinc-50 text-xs text-zinc-500 dark:bg-zinc-900">
                <tr>
                  <th className="px-3 py-2 font-medium">File</th>
                  <th className="px-3 py-2 font-medium">Category</th>
                  <th className="px-3 py-2 font-medium">Status</th>
                  <th className="px-3 py-2 font-medium">Chunks</th>
                  <th className="px-3 py-2 font-medium">Size</th>
                  {isAdmin && <th className="px-3 py-2 font-medium">Actions</th>}
                </tr>
              </thead>
              <tbody>
                {docs.map((doc) => (
                  <tr key={doc.id} className="border-t border-zinc-100 dark:border-zinc-800">
                    <td className="px-3 py-2.5">
                      <div className="font-medium">{doc.filename}</div>
                      {doc.error && <div className="text-xs text-red-600">{doc.error}</div>}
                    </td>
                    <td className="px-3 py-2.5 text-zinc-500">{doc.category?.name ?? "—"}</td>
                    <td className="px-3 py-2.5">
                      <StatusPill status={doc.status} />
                    </td>
                    <td className="px-3 py-2.5">{doc.chunk_count}</td>
                    <td className="px-3 py-2.5 text-zinc-500">{formatBytes(doc.size_bytes)}</td>
                    {isAdmin && (
                      <td className="px-3 py-2.5">
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => void reindex(doc)}
                            className="text-xs text-zinc-600 hover:underline"
                          >
                            Reindex
                          </button>
                          <button
                            type="button"
                            onClick={() => void removeDoc(doc)}
                            className="text-xs text-red-600 hover:underline"
                          >
                            Delete
                          </button>
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
