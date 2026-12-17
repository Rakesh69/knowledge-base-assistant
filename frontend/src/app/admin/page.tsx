"use client";

import { AdminPanel } from "@/components/admin/admin-panel";
import { AppShell } from "@/components/layout/app-shell";

export default function AdminPage() {
  return (
    <AppShell>
      <AdminPanel />
    </AppShell>
  );
}
