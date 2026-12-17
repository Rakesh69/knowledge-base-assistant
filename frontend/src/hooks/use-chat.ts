"use client";

import { useCallback, useRef, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { ChatMessage } from "@/lib/types";

function id() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const locked = useRef(false);

  const send = useCallback(async (question: string, categoryId?: number | null) => {
    const text = question.trim();
    if (!text || locked.current) return;

    locked.current = true;
    setBusy(true);

    const userMsg: ChatMessage = { id: id(), role: "user", content: text };
    const pendingId = id();
    setMessages((m) => [
      ...m,
      userMsg,
      { id: pendingId, role: "assistant", content: "", pending: true },
    ]);

    try {
      const res = await api.ask(text, categoryId);
      setMessages((m) =>
        m.map((msg) =>
          msg.id === pendingId
            ? {
                ...msg,
                content: res.answer,
                sources: res.sources,
                pending: false,
              }
            : msg,
        ),
      );
    } catch (err) {
      const message = err instanceof ApiError ? err.message : "Something went wrong.";
      setMessages((m) =>
        m.map((msg) =>
          msg.id === pendingId ? { ...msg, content: message, pending: false, error: true } : msg,
        ),
      );
    } finally {
      locked.current = false;
      setBusy(false);
    }
  }, []);

  const clear = useCallback(() => setMessages([]), []);

  return { messages, busy, send, clear };
}
