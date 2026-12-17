"use client";

import { DocumentsPanel } from "@/components/documents/documents-panel";
import { AppShell } from "@/components/layout/app-shell";

export default function DocumentsPage() {
  return (
    <AppShell>
      <DocumentsPanel />
    </AppShell>
  );
}
