"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowLeft, CalendarDays, FileText, HeartPulse, ShieldCheck, UserRound } from "lucide-react";
import Link from "next/link";
import AppShell from "@/components/app-shell";
import { ApiClientError, apiRequest } from "@/lib/api";
import { getToken, organizationHeaders } from "@/lib/auth";

type Client = { id: string; name: string; age: number; email?: string; phone?: string; address?: string; status: string; programs?: Array<{ id: string; name: string; status: string }> };
type TimelineEvent = { id: string; event_type: string; title: string; description?: string; created_at: string };

export default function ClientDetailView({ id }: { id: string }) {
  const router = useRouter();
  const [client, setClient] = useState<Client | null>(null);
  const [timeline, setTimeline] = useState<TimelineEvent[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!getToken()) { router.replace("/login"); return; }
    Promise.all([
      apiRequest<Client>(`/clients/${id}`, { headers: organizationHeaders() }),
      apiRequest<TimelineEvent[]>(`/clients/${id}/timeline`, { headers: organizationHeaders() }),
    ]).then(([profile, events]) => { setClient(profile); setTimeline(events); }).catch((caught) => setError(caught instanceof ApiClientError ? caught.message : "Unable to load client."));
  }, [id, router]);

  return (
    <AppShell title="Client record" subtitle="Profile, enrollment, and timeline">
      <Link href="/clients" className="mb-5 inline-flex items-center gap-2 text-sm font-bold text-slate-500 hover:text-emerald-700"><ArrowLeft size={16} />Back to clients</Link>
      {error && <div role="alert" className="mb-6 rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      {!client ? <div className="grid min-h-96 place-items-center rounded-2xl border border-slate-200 bg-white text-sm text-slate-400">Loading client record…</div> : (
        <div className="grid gap-6 xl:grid-cols-[360px_1fr]">
          <aside className="space-y-6">
            <section className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
              <div className="flex items-center gap-4"><span className="grid h-16 w-16 place-items-center rounded-2xl bg-emerald-700 text-xl font-bold text-white">{client.name.split(" ").map((word) => word[0]).join("").slice(0, 2).toUpperCase()}</span><div><h2 className="text-xl font-bold text-slate-950">{client.name}</h2><p className="mt-1 text-sm text-slate-500">Age {client.age}</p></div></div>
              <div className="mt-6 space-y-3 border-t border-slate-100 pt-5">
                <div className="flex items-center gap-3 text-sm"><UserRound size={16} className="text-slate-400" /><span className="text-slate-500">Status</span><span className="ml-auto font-bold capitalize text-slate-800">{client.status}</span></div>
                {client.email && <div className="flex items-center gap-3 text-sm"><ShieldCheck size={16} className="text-slate-400" /><span className="truncate text-slate-600">{client.email}</span></div>}
                {client.phone && <div className="flex items-center gap-3 text-sm"><CalendarDays size={16} className="text-slate-400" /><span className="text-slate-600">{client.phone}</span></div>}
              </div>
            </section>
            <section className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm"><div className="flex items-center gap-3"><HeartPulse size={18} className="text-emerald-700" /><h3 className="font-bold text-slate-950">Program enrollment</h3></div><div className="mt-5 space-y-2">{client.programs?.length ? client.programs.map((program) => <div key={program.id} className="rounded-xl bg-slate-50 p-3"><p className="text-sm font-bold text-slate-800">{program.name}</p><p className="mt-1 text-xs capitalize text-slate-400">{program.status}</p></div>) : <p className="rounded-xl border border-dashed border-slate-200 p-4 text-sm text-slate-400">No active enrollments</p>}</div></section>
          </aside>

          <section className="rounded-2xl border border-slate-200/80 bg-white shadow-sm"><div className="flex items-center justify-between border-b border-slate-100 px-6 py-5"><div><h3 className="font-bold text-slate-950">Client timeline</h3><p className="mt-1 text-xs text-slate-400">Clinical and administrative history</p></div></div><div className="p-6">{timeline.length === 0 ? <div className="grid min-h-72 place-items-center text-center"><div><FileText size={24} className="mx-auto text-slate-300" /><p className="mt-3 font-bold text-slate-700">No timeline events</p></div></div> : <div>{timeline.map((event, index) => <article key={event.id} className="relative flex gap-5 pb-7"><span className="relative z-10 grid h-9 w-9 shrink-0 place-items-center rounded-full border-4 border-white bg-emerald-100 text-emerald-700"><FileText size={14} /></span>{index < timeline.length - 1 && <span className="absolute bottom-0 left-[17px] top-9 w-px bg-slate-200" />}<div className="pt-0.5"><p className="font-bold text-slate-800">{event.title}</p>{event.description && <p className="mt-1 text-sm text-slate-500">{event.description}</p>}<p className="mt-2 text-xs text-slate-400">{new Date(event.created_at).toLocaleString()}</p></div></article>)}</div>}</div></section>
        </div>
      )}
    </AppShell>
  );
}
