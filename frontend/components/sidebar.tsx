"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  BookOpen,
  FileSearch,
  LayoutDashboard,
  Upload,
} from "lucide-react";
import { cn } from "@/lib/utils";

const NAV = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/upload", label: "Upload artwork", icon: Upload },
  { href: "/rulebooks", label: "Rulebooks", icon: BookOpen },
  { href: "/analyses", label: "Audits", icon: FileSearch },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="flex w-60 shrink-0 flex-col border-r border-slate-200 bg-white">
      <div className="flex items-center gap-2 border-b border-slate-100 px-5 py-5">
        <BarChart3 className="h-5 w-5 text-slate-900" />
        <div>
          <div className="text-sm font-semibold leading-tight">Artwork Auditor</div>
          <div className="text-[11px] text-slate-500">Launch readiness</div>
        </div>
      </div>
      <nav className="flex-1 space-y-1 p-3">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex items-center gap-2 rounded-md px-3 py-2 text-sm",
                active
                  ? "bg-slate-900 text-white"
                  : "text-slate-600 hover:bg-slate-100",
              )}
            >
              <Icon className="h-4 w-4" />
              {label}
            </Link>
          );
        })}
      </nav>
      <div className="border-t border-slate-100 px-5 py-4 text-[11px] leading-relaxed text-slate-500">
        Decision support only. Every FAIL and NEEDS_REVIEW requires a human
        reviewer before launch.
      </div>
    </aside>
  );
}
