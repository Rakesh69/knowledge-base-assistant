import type { ChatMessage, Source } from "@/lib/types";
import { cn } from "@/lib/cn";

function AnswerBody({ text }: { text: string }) {
  const parts = text.split(/(\[\d+\])/g);
  return (
    <>
      {parts.map((part, i) =>
        /^\[\d+\]$/.test(part) ? (
          <span
            key={i}
            className="mx-0.5 inline-block rounded bg-indigo-500/15 px-1 text-xs font-semibold text-indigo-600 dark:text-indigo-300"
          >
            {part.slice(1, -1)}
          </span>
        ) : (
          <span key={i}>{part}</span>
        ),
      )}
    </>
  );
}

function Sources({ sources }: { sources: Source[] }) {
  return (
    <div className="mt-2 space-y-1.5">
      <p className="text-[11px] font-medium tracking-wide text-zinc-500 uppercase">Sources</p>
      {sources.map((s, i) => (
        <details
          key={`${s.chunk_id}-${i}`}
          className="rounded-lg border border-zinc-200 bg-white text-sm dark:border-zinc-800 dark:bg-zinc-900"
        >
          <summary className="flex cursor-pointer list-none items-center gap-2 px-2.5 py-1.5">
            <span className="rounded bg-indigo-500/15 px-1.5 text-xs font-semibold text-indigo-600 dark:text-indigo-300">
              {i + 1}
            </span>
            <span className="min-w-0 flex-1 truncate">{s.filename}</span>
            {s.category && (
              <span className="hidden rounded bg-zinc-100 px-1.5 text-[11px] text-zinc-600 sm:inline dark:bg-zinc-800 dark:text-zinc-400">
                {s.category}
              </span>
            )}
            <span className="text-[11px] text-zinc-500">{Math.round(s.score * 100)}%</span>
          </summary>
          <p className="border-t border-zinc-100 px-2.5 py-2 text-zinc-600 whitespace-pre-wrap dark:border-zinc-800 dark:text-zinc-400">
            {s.section ? `${s.section}\n\n` : ""}
            {s.page ? `Page ${s.page}\n\n` : ""}
            {s.text}
          </p>
        </details>
      ))}
    </div>
  );
}

export function MessageBubble({ message }: { message: ChatMessage }) {
  const isUser = message.role === "user";

  return (
    <div
      className={cn("flex w-full max-w-3xl flex-col", isUser ? "self-end items-end" : "self-start")}
    >
      <div
        className={cn(
          "rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed break-words whitespace-pre-wrap",
          isUser && "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900",
          !isUser &&
            !message.error &&
            "border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900",
          message.error &&
            "border border-red-300 bg-red-50 text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300",
        )}
      >
        {message.pending ? (
          <span className="inline-flex gap-1 py-1" aria-label="Thinking">
            {[0, 1, 2].map((n) => (
              <span
                key={n}
                className="h-1.5 w-1.5 animate-pulse rounded-full bg-zinc-400"
                style={{ animationDelay: `${n * 120}ms` }}
              />
            ))}
          </span>
        ) : isUser ? (
          message.content
        ) : (
          <AnswerBody text={message.content} />
        )}
      </div>
      {!!message.sources?.length && <Sources sources={message.sources} />}
    </div>
  );
}
