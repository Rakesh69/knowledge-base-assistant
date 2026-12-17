"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { useAuth } from "@/context/auth";
import { useToast } from "@/context/toast";
import { ApiError, api } from "@/lib/api";
import type { AdminStats } from "@/lib/types";

function Stat({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded-xl border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-zinc-950">
      <p className="text-xs text-zinc-500">{label}</p>
      <p className="mt-1 text-xl font-semibold tabular-nums sm:text-2xl">{value}</p>
    </div>
  );
}

export function AdminPanel() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const notify = useToast();
  const [stats, setStats] = useState<AdminStats | null>(null);

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (user.role !== "admin") {
      router.replace("/");
      return;
    }

    api
      .adminStats()
      .then(setStats)
      .catch((err) => {
        notify(err instanceof ApiError ? err.message : "Could not load stats", "error");
      });
  }, [user, loading, router, notify]);

  if (!stats) {
    return <p className="p-5 text-sm text-zinc-500">Loading dashboard…</p>;
  }

  const t = stats.totals;
  const maxDay = Math.max(1, ...stats.queries_per_day.map((d) => d.count));

  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col gap-5 p-3 sm:p-5">
      <div>
        <h1 className="text-lg font-semibold sm:text-xl">Admin</h1>
        <p className="text-sm text-zinc-500">Usage across the knowledge base.</p>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
        <Stat label="Users" value={t.users} />
        <Stat label="Documents" value={t.documents} />
        <Stat label="Ready" value={t.documents_ready} />
        <Stat label="Failed" value={t.documents_failed} />
        <Stat label="Chunks" value={t.chunks} />
        <Stat label="Queries (7d)" value={t.queries_last_7_days} />
        <Stat label="Avg latency" value={`${t.avg_latency_ms} ms`} />
        <Stat label="Unanswered" value={t.unanswered_queries} />
      </div>

      <section className="rounded-xl border border-zinc-200 bg-white p-3 sm:p-4 dark:border-zinc-800 dark:bg-zinc-950">
        <h2 className="text-sm font-medium">Queries / day</h2>
        <div className="mt-3 flex h-28 items-end gap-1 overflow-x-auto">
          {stats.queries_per_day.map((d) => (
            <div key={d.day} className="flex min-w-[18px] flex-1 flex-col items-center gap-1">
              <div
                className="w-full rounded-t bg-zinc-900 dark:bg-zinc-200"
                style={{ height: `${(d.count / maxDay) * 100}%`, minHeight: d.count ? 4 : 1 }}
                title={`${d.day}: ${d.count}`}
              />
            </div>
          ))}
        </div>
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-xl border border-zinc-200 bg-white p-3 sm:p-4 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium">Top questions</h2>
          <ul className="mt-2 space-y-2">
            {stats.top_questions.length === 0 && (
              <li className="text-sm text-zinc-500">No questions yet.</li>
            )}
            {stats.top_questions.map((q) => (
              <li key={q.question} className="flex justify-between gap-3 text-sm">
                <span className="min-w-0 truncate">{q.question}</span>
                <span className="shrink-0 tabular-nums text-zinc-500">{q.count}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-xl border border-zinc-200 bg-white p-3 sm:p-4 dark:border-zinc-800 dark:bg-zinc-950">
          <h2 className="text-sm font-medium">By category</h2>
          <ul className="mt-2 space-y-2">
            {stats.documents_by_category.map((c) => (
              <li key={c.category} className="flex justify-between gap-3 text-sm">
                <span>{c.category}</span>
                <span className="tabular-nums text-zinc-500">{c.documents}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <section className="rounded-xl border border-zinc-200 bg-white p-3 sm:p-4 dark:border-zinc-800 dark:bg-zinc-950">
        <h2 className="text-sm font-medium">Recent queries</h2>
        <ul className="mt-2 divide-y divide-zinc-100 dark:divide-zinc-800">
          {stats.recent_queries.map((q) => (
            <li
              key={q.id}
              className="flex flex-col gap-0.5 py-2 text-sm sm:flex-row sm:items-center sm:justify-between"
            >
              <span className="min-w-0 truncate">{q.question}</span>
              <span className="shrink-0 text-xs text-zinc-500">
                {q.user ?? "—"} · {q.source_count} sources · {q.latency_ms} ms
              </span>
            </li>
          ))}
        </ul>
      </section>

      {stats.failed_documents.length > 0 && (
        <section className="rounded-xl border border-red-200 bg-red-50 p-3 sm:p-4 dark:border-red-900 dark:bg-red-950/30">
          <h2 className="text-sm font-medium text-red-800 dark:text-red-300">Failed indexes</h2>
          <ul className="mt-2 space-y-1 text-sm">
            {stats.failed_documents.map((d) => (
              <li key={d.id}>
                <span className="font-medium">{d.filename}</span>
                {d.error ? ` — ${d.error}` : ""}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
