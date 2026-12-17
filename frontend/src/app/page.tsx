"use client";

import { AskPanel } from "@/components/chat/ask-panel";
import { AppShell } from "@/components/layout/app-shell";

export default function HomePage() {
  return (
    <AppShell>
      <div className="h-[calc(100dvh-3rem)] md:h-dvh">
        <AskPanel />
      </div>
    </AppShell>
  );
}
