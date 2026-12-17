"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useAuth } from "@/context/auth";
import { cn } from "@/lib/cn";

const links = [
  { href: "/", label: "Ask" },
  { href: "/documents", label: "Documents" },
  { href: "/admin", label: "Admin", adminOnly: true },
] as const;

type Props = {
  open: boolean;
  onClose: () => void;
};

export function SideNav({ open, onClose }: Props) {
  const pathname = usePathname();
  const { user, logout } = useAuth();

  return (
    <>
      <button
        type="button"
        aria-label="Close menu"
        className={cn(
          "fixed inset-0 z-40 bg-black/40 transition md:hidden",
          open ? "opacity-100" : "pointer-events-none opacity-0",
        )}
        onClick={onClose}
      />

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-[min(100%,18rem)] flex-col border-r border-zinc-200 bg-white transition-transform dark:border-zinc-800 dark:bg-zinc-950 md:static md:z-0 md:w-60 md:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="border-b border-zinc-200 px-4 py-4 dark:border-zinc-800">
          <p className="text-sm font-semibold tracking-tight">Knowledge Base</p>
          <p className="mt-0.5 truncate text-xs text-zinc-500">
            {user ? `${user.name} · ${user.role}` : "Signed out"}
          </p>
        </div>

        <nav className="flex flex-1 flex-col gap-1 p-3">
          {links
            .filter((l) => !("adminOnly" in l && l.adminOnly) || user?.role === "admin")
            .map((link) => {
              const active = pathname === link.href;
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  onClick={onClose}
                  className={cn(
                    "rounded-lg px-3 py-2 text-sm transition",
                    active
                      ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-900"
                      : "text-zinc-700 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-900",
                  )}
                >
                  {link.label}
                </Link>
              );
            })}
        </nav>

        <div className="border-t border-zinc-200 p-3 dark:border-zinc-800">
          <button
            type="button"
            onClick={() => {
              logout();
              onClose();
            }}
            className="w-full rounded-lg px-3 py-2 text-left text-sm text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-900"
          >
            Sign out
          </button>
        </div>
      </aside>
    </>
  );
}

export function TopBar({ onMenu }: { onMenu: () => void }) {
  return (
    <header className="flex items-center gap-3 border-b border-zinc-200 bg-white px-3 py-2.5 md:hidden dark:border-zinc-800 dark:bg-zinc-950">
      <button
        type="button"
        onClick={onMenu}
        className="rounded-md border border-zinc-200 px-2.5 py-1.5 text-sm dark:border-zinc-700"
        aria-label="Open menu"
      >
        Menu
      </button>
      <span className="text-sm font-medium">Knowledge Base</span>
    </header>
  );
}

