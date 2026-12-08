"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity, Building2, CalendarDays, ClipboardList, HeartPulse, LayoutDashboard,
  LogOut, Menu, Stethoscope, Users, X, ChartNoAxesCombined,
} from "lucide-react";
import {
  clearSession, getToken,
  getOrganizationIdSnapshot, getOrganizationIdServerSnapshot,
  getUserNameSnapshot, getUserNameServerSnapshot,
  subscribeToSessionChange,
} from "@/lib/auth";
import { useSyncExternalStore } from "react";

const navigation = [
  { label: "Overview", href: "/dashboard", icon: LayoutDashboard },
  { label: "Organizations", href: "/organizations", icon: Building2 },
  { label: "Clients", href: "/clients", icon: Users },
  { label: "Programs", href: "/programs", icon: HeartPulse },
  { label: "Care & appointments", href: "/care", icon: CalendarDays },
  { label: "Service delivery", href: "/service-delivery", icon: ClipboardList },
  { label: "Reports", href: "/reports", icon: ChartNoAxesCombined },
  { label: "Team", href: "/team", icon: Users },
];

export default function AppShell({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const organizationId = useSyncExternalStore(
    subscribeToSessionChange,
    getOrganizationIdSnapshot,
    getOrganizationIdServerSnapshot,
  );
  const userName = useSyncExternalStore(
    subscribeToSessionChange,
    getUserNameSnapshot,
    getUserNameServerSnapshot,
  );

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
    }
  }, [router]);

  function signOut() {
    clearSession();
    router.replace("/login");
  }

  return (
    <div className="min-h-screen bg-[#f4f7f6] text-slate-900">
      {open && <button aria-label="Close navigation" className="fixed inset-0 z-40 bg-slate-950/30 backdrop-blur-sm lg:hidden" onClick={() => setOpen(false)} />}

      <aside className={`fixed inset-y-0 left-0 z-50 flex w-[272px] flex-col border-r border-slate-200/80 bg-white transition-transform lg:translate-x-0 ${open ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="flex h-20 items-center justify-between px-6">
          <Link href="/dashboard" className="flex items-center gap-3">
            <span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-700 text-white shadow-lg shadow-emerald-700/20"><Stethoscope size={21} /></span>
            <div><p className="text-sm font-bold leading-tight text-slate-950">CareConnect</p><p className="mt-0.5 text-[11px] font-medium uppercase tracking-[0.16em] text-slate-400">Health system</p></div>
          </Link>
          <button className="lg:hidden" onClick={() => setOpen(false)}><X size={20} /></button>
        </div>

        <nav className="flex-1 px-4 py-5">
          <p className="mb-3 px-3 text-[11px] font-bold uppercase tracking-[0.16em] text-slate-400">Workspace</p>
          <div className="space-y-1">
            {navigation.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link key={item.href} href={item.href} onClick={() => setOpen(false)} className={`flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-semibold transition ${active ? "bg-emerald-50 text-emerald-800" : "text-slate-600 hover:bg-slate-50 hover:text-slate-950"}`}>
                  <Icon size={18} strokeWidth={active ? 2.4 : 1.8} />{item.label}
                </Link>
              );
            })}
          </div>
        </nav>

        <div className="border-t border-slate-100 p-4">
          <div className="mb-3 rounded-2xl bg-slate-50 p-3">
            <div className="flex items-center gap-3"><span className="grid h-9 w-9 place-items-center rounded-full bg-slate-900 text-xs font-bold text-white">{userName.slice(0, 2).toUpperCase()}</span><div className="min-w-0"><p className="truncate text-sm font-bold capitalize text-slate-800">{userName}</p><p className="text-xs text-slate-500">{organizationId ? "Active workspace" : "No workspace"}</p></div></div>
          </div>
          <button onClick={signOut} className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold text-slate-500 transition hover:bg-red-50 hover:text-red-700"><LogOut size={17} />Sign out</button>
        </div>
      </aside>

      <div className="lg:pl-[272px]">
        <header className="sticky top-0 z-30 flex h-20 items-center justify-between border-b border-slate-200/80 bg-white/90 px-5 backdrop-blur-xl sm:px-8">
          <div className="flex items-center gap-3"><button className="grid h-10 w-10 place-items-center rounded-xl border border-slate-200 lg:hidden" onClick={() => setOpen(true)}><Menu size={19} /></button><div><h1 className="text-lg font-bold text-slate-950 sm:text-xl">{title}</h1>{subtitle && <p className="mt-0.5 hidden text-xs text-slate-500 sm:block">{subtitle}</p>}</div></div>
          <div className="flex items-center gap-2"><span className="hidden items-center gap-2 rounded-full border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-600 sm:flex"><Activity size={14} className="text-emerald-600" />System operational</span></div>
        </header>
        <main className="mx-auto max-w-[1500px] p-5 sm:p-8">{children}</main>
      </div>
    </div>
  );
}
