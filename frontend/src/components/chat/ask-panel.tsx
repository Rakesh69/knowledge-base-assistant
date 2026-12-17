"use client";

import { useEffect, useRef, useState } from "react";

import { MessageBubble } from "@/components/chat/message-bubble";
import { useChat } from "@/hooks/use-chat";
import { api } from "@/lib/api";
import type { Category } from "@/lib/types";

export function AskPanel() {
  const { messages, busy, send, clear } = useChat();
  const [draft, setDraft] = useState("");
  const [categories, setCategories] = useState<Category[]>([]);
  const [categoryId, setCategoryId] = useState<number | "">("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    api
      .listCategories()
      .then(setCategories)
      .catch(() => setCategories([]));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [draft]);

  function submit() {
    const q = draft.trim();
    if (!q || busy) return;
    void send(q, categoryId === "" ? null : categoryId);
    setDraft("");
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200 px-3 py-2.5 sm:px-5 dark:border-zinc-800">
        <div>
          <h1 className="text-base font-semibold sm:text-lg">Ask</h1>
          <p className="text-xs text-zinc-500 sm:text-sm">
            Answers come from your indexed documents.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="sr-only" htmlFor="category">
            Category filter
          </label>
          <select
            id="category"
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value ? Number(e.target.value) : "")}
            className="max-w-[10rem] rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-sm dark:border-zinc-700 dark:bg-zinc-900 sm:max-w-none"
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
          {messages.length > 0 && (
            <button
              type="button"
              onClick={clear}
              disabled={busy}
              className="rounded-lg px-2.5 py-1.5 text-sm text-zinc-500 hover:bg-zinc-100 disabled:opacity-50 dark:hover:bg-zinc-900"
            >
              New chat
            </button>
          )}
        </div>
      </div>

      <div className="flex flex-1 flex-col gap-3 overflow-y-auto px-3 py-4 sm:px-5 sm:py-6">
        {messages.length === 0 ? (
          <div className="m-auto max-w-md px-2 text-center">
            <h2 className="text-xl font-semibold sm:text-2xl">Ask your docs anything</h2>
            <p className="mt-2 text-sm text-zinc-500">
              Try: “How many days of annual leave do employees get?”
            </p>
          </div>
        ) : (
          messages.map((m) => <MessageBubble key={m.id} message={m} />)
        )}
        <div ref={bottomRef} />
      </div>

      <form
        className="border-t border-zinc-200 bg-white p-3 sm:px-5 sm:py-4 dark:border-zinc-800 dark:bg-zinc-950"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <div className="mx-auto flex max-w-3xl items-end gap-2">
          <textarea
            ref={textareaRef}
            rows={1}
            maxLength={2000}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                submit();
              }
            }}
            placeholder="Ask a question…"
            aria-label="Your question"
            className="max-h-40 min-h-[42px] flex-1 resize-none rounded-xl border border-zinc-200 bg-zinc-50 px-3 py-2.5 text-sm outline-none focus:border-zinc-400 dark:border-zinc-700 dark:bg-zinc-900"
          />
          <button
            type="submit"
            disabled={busy || !draft.trim()}
            className="rounded-xl bg-zinc-900 px-4 py-2.5 text-sm font-medium text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
          >
            {busy ? "…" : "Send"}
          </button>
        </div>
        <p className="mx-auto mt-1.5 max-w-3xl text-[11px] text-zinc-500">
          Enter to send · Shift+Enter for a new line
        </p>
      </form>
    </div>
  );
}
