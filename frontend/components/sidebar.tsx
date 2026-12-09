"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bot,
  ClipboardList,
  DollarSign,
  FlaskConical,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Monitor,
  PlayCircle,
  Settings,
  SlidersHorizontal,
  UserRound,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { createClient } from "@/lib/supabase/client";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";

const NAV = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/dashboard/studies", label: "Study Tracker", icon: ClipboardList },
  { href: "/dashboard/testing", label: "Survey Testing", icon: FlaskConical },
  { href: "/dashboard/sessions", label: "Browser Sessions", icon: Monitor },
  { href: "/dashboard/assistant", label: "AI Assistant", icon: Bot },
  { href: "/dashboard/earnings", label: "Earnings Tracker", icon: DollarSign },
  { href: "/dashboard/activity", label: "Activity Logs", icon: Activity },
  { href: "/dashboard/research/accounts", label: "Research Accounts", icon: KeyRound },
  { href: "/dashboard/research/profiles", label: "Synthetic Profiles", icon: UserRound },
  { href: "/dashboard/research/discovery", label: "Discovery & Filters", icon: SlidersHorizontal },
  { href: "/dashboard/automation", label: "Automation Center", icon: PlayCircle },
  { href: "/dashboard/analytics", label: "Research Analytics", icon: BarChart3 },
  { href: "/dashboard/settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();
  const router = useRouter();

  const signOut = async () => {
    await createClient().auth.signOut();
    router.push("/login");
    router.refresh();
  };

  return (
    <aside className="flex h-screen w-60 flex-col border-r bg-card">
      <div className="flex h-14 items-center gap-2 border-b px-4">
        <Bot className="h-5 w-5 text-primary" />
        <span className="font-semibold text-sm">AI Survey Assistant</span>
      </div>
      <nav className="flex-1 space-y-1 p-2">
        {NAV.map(({ href, label, icon: Icon }) => {
          const active = href === "/dashboard" ? pathname === href : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              className={cn(
                "flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors",
                active
                  ? "bg-primary/10 text-primary font-medium"
                  : "text-muted-foreground hover:bg-accent hover:text-foreground"
              )}
            >
              <Icon className="h-4 w-4" />
              {label}
            </Link>
          );
        })}
      </nav>
      <div className="flex items-center justify-between border-t p-3">
        <ThemeToggle />
        <Button variant="ghost" size="sm" onClick={signOut}>
          <LogOut className="h-4 w-4" /> Sign out
        </Button>
      </div>
    </aside>
  );
}
