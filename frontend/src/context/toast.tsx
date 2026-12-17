"use client";

import { createContext, useCallback, useContext, useMemo, useRef, useState } from "react";

import { cn } from "@/lib/cn";

type Kind = "info" | "success" | "error";

type Toast = { id: number; kind: Kind; message: string };

type Notify = (message: string, kind?: Kind) => void;

const ToastCtx = createContext<Notify | null>(null);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<Toast[]>([]);
  const nextId = useRef(1);

  const notify = useCallback<Notify>((message, kind = "info") => {
    const id = nextId.current++;
    setItems((prev) => [...prev, { id, kind, message }]);
    window.setTimeout(
      () => setItems((prev) => prev.filter((t) => t.id !== id)),
      kind === "error" ? 6500 : 3500,
    );
  }, []);

  const value = useMemo(() => notify, [notify]);

  return (
    <ToastCtx.Provider value={value}>
      {children}
      <div className="pointer-events-none fixed inset-x-3 bottom-3 z-50 flex flex-col gap-2 sm:inset-x-auto sm:right-4 sm:bottom-4">
        {items.map((t) => (
          <div
            key={t.id}
            className={cn(
              "pointer-events-auto rounded-lg border bg-white px-3.5 py-2.5 text-sm shadow-lg dark:bg-zinc-900",
              t.kind === "error" &&
                "border-red-300 text-red-700 dark:border-red-800 dark:text-red-300",
              t.kind === "success" && "border-emerald-300 dark:border-emerald-800",
              t.kind === "info" && "border-zinc-200 dark:border-zinc-700",
            )}
          >
            {t.message}
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

export function useToast() {
  const notify = useContext(ToastCtx);
  if (!notify) throw new Error("useToast must be used inside ToastProvider");
  return notify;
}
