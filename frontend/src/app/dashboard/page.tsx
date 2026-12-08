"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, CalendarDays, ClipboardCheck, TrendingUp, UserPlus, Users } from "lucide-react";
import AppShell from "@/components/app-shell";
import { apiRequest } from "@/lib/api";
import { getOrganizationId, getToken, organizationHeaders } from "@/lib/auth";

type Dashboard = Record<string, number | string | Record<string, unknown>>;

export default function DashboardPage() {
  const router = useRouter();
  const [data, setData] = useState<Dashboard | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!getToken()) return;
    if (!getOrganizationId()) {
      router.replace("/organizations");
      return;
    }
    apiRequest<Dashboard>("/reports/dashboard", { headers: organizationHeaders() })
      .then(setData)
      .finally(() => setLoading(false));
  }, [router]);

  const metrics = [
    { label: "Active clients", value: String(data?.total_clients ?? "—"), note: "Registered in this workspace", icon: Users, color: "bg-blue-50 text-blue-700" },
    { label: "Active programs", value: String(data?.active_programs ?? "—"), note: "Currently accepting patients", icon: ClipboardCheck, color: "bg-emerald-50 text-emerald-700" },
    { label: "Appointments", value: String(data?.appointments ?? "—"), note: "Scheduled and completed", icon: CalendarDays, color: "bg-violet-50 text-violet-700" },
    { label: "Follow-ups due", value: String(data?.follow_ups_due ?? "—"), note: "Requires attention", icon: TrendingUp, color: "bg-amber-50 text-amber-700" },
  ];

  return (
    <AppShell title="Overview" subtitle="Today’s workspace activity">
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map((metric) => {
          const Icon = metric.icon;
          return <article key={metric.label} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"><div className="flex items-start justify-between"><div><p className="text-sm font-semibold text-slate-500">{metric.label}</p><p className="mt-3 text-3xl font-bold tracking-tight text-slate-950">{loading ? "—" : metric.value}</p></div><span className={`grid h-11 w-11 place-items-center rounded-xl ${metric.color}`}><Icon size={20} /></span></div><p className="mt-4 text-xs text-slate-400">{metric.note}</p></article>;
        })}
      </section>

      <section className="mt-6 grid gap-6 xl:grid-cols-[1.55fr_0.75fr]">
        <article className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-100 px-6 py-5"><div><h2 className="font-bold text-slate-950">Recent activity</h2><p className="mt-1 text-xs text-slate-400">Latest workspace updates</p></div><button className="text-sm font-semibold text-emerald-700">View report</button></div>
          <div className="grid min-h-[280px] place-items-center px-6 py-12 text-center"><div><span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-slate-100 text-slate-400"><CalendarDays size={24} /></span><p className="mt-4 font-semibold text-slate-700">Activity will appear here</p><p className="mt-1 max-w-sm text-sm text-slate-400">Appointments, registrations, and follow-ups will be summarized for this workspace.</p></div></div>
        </article>

        <aside className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
          <h2 className="font-bold text-slate-950">Quick actions</h2><p className="mt-1 text-xs text-slate-400">Common workspace tasks</p>
          <div className="mt-5 space-y-3">
            {[{ label: "Register a client", href: "/clients", icon: UserPlus }, { label: "View organizations", href: "/organizations", icon: Users }, { label: "Manage programs", href: "/programs", icon: ClipboardCheck }].map((action) => { const Icon = action.icon; return <a key={action.label} href={action.href} className="group flex items-center justify-between rounded-xl border border-slate-200 p-4 transition hover:border-emerald-200 hover:bg-emerald-50/40"><span className="flex items-center gap-3 text-sm font-semibold text-slate-700"><span className="grid h-9 w-9 place-items-center rounded-lg bg-slate-100 text-slate-600 group-hover:bg-white group-hover:text-emerald-700"><Icon size={17} /></span>{action.label}</span><ArrowRight size={16} className="text-slate-300 group-hover:text-emerald-700" /></a>; })}
          </div>
        </aside>
      </section>
    </AppShell>
  );
}
