import type { Metadata } from "next";

import { AuthProvider } from "@/context/auth";
import { ToastProvider } from "@/context/toast";

import "./globals.css";

export const metadata: Metadata = {
  title: "Knowledge Base Assistant",
  description: "Ask questions about your company documents with cited answers.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="h-full">
      <body className="min-h-full bg-zinc-50 text-zinc-900 antialiased dark:bg-zinc-950 dark:text-zinc-100">
        <AuthProvider>
          <ToastProvider>{children}</ToastProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
