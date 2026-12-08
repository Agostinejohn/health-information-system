"use client";

import { FormEvent, useEffect, useState } from "react";
import { CalendarDays, Clock3, Plus } from "lucide-react";
import AppShell from "@/components/app-shell";
import { ApiClientError, apiRequest } from "@/lib/api";
import { getToken, organizationHeaders } from "@/lib/auth";

type Appointment = { id: string; client_id: string; scheduled_at: string; reason?: string; status: string };
type FollowUp = { id: string; client_id: string; due_at: string; title: string; priority: string; status: string };

export default function CarePage() {
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [followUps, setFollowUps] = useState<FollowUp[]>([]);
  const [clientId, setClientId] = useState("");
  const [scheduledAt, setScheduledAt] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    if (!getToken()) return;
    Promise.all([
      apiRequest<Appointment[]>("/appointments", { headers: organizationHeaders() }),
      apiRequest<FollowUp[]>("/follow-ups", { headers: organizationHeaders() }),
    ]).then(([appointmentsResult, followUpsResult]) => {
      setAppointments(appointmentsResult);
      setFollowUps(followUpsResult);
    }).catch((caught) => setError(caught instanceof ApiClientError ? caught.message : "Unable to load care activity."));
  }, []);

  async function createAppointment(event: FormEvent) {
    event.preventDefault();
    setCreating(true);
    setError("");
    try {
      const appointment = await apiRequest<Appointment>("/appointments", {
        method: "POST",
        headers: organizationHeaders(),
        body: JSON.stringify({ client_id: clientId, scheduled_at: scheduledAt, reason: reason || undefined }),
      });
      setAppointments((current) => [appointment, ...current]);
      setClientId(""); setScheduledAt(""); setReason("");
    } catch (caught) { setError(caught instanceof ApiClientError ? caught.message : "Unable to schedule appointment."); }
    finally { setCreating(false); }
  }

  return (
    <AppShell title="Care & appointments" subtitle="Coordinate visits and follow-ups">
      {error && <div role="alert" className="mb-6 rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <div className="space-y-6">
          <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-5 sm:px-6"><div><h2 className="font-bold text-slate-950">Appointments</h2><p className="mt-1 text-xs text-slate-400">Upcoming and completed visits</p></div><span className="rounded-full bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-700">{appointments.length} records</span></div>
            <div className="p-5 sm:p-6">{appointments.length === 0 ? <div className="grid min-h-52 place-items-center text-center"><div><CalendarDays className="mx-auto text-slate-300" size={28} /><p className="mt-4 font-bold text-slate-700">No appointments scheduled</p></div></div> : <div className="space-y-3">{appointments.map((appointment) => <article key={appointment.id} className="flex items-center gap-4 rounded-xl border border-slate-100 p-4"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-violet-50 text-violet-700"><CalendarDays size={18} /></span><div className="min-w-0 flex-1"><p className="truncate text-sm font-bold text-slate-800">{appointment.reason || "Clinical appointment"}</p><p className="mt-1 text-xs text-slate-400">{new Date(appointment.scheduled_at).toLocaleString()}</p></div><span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-bold capitalize text-slate-600">{appointment.status}</span></article>)}</div>}</div>
          </section>

          <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm"><div className="border-b border-slate-100 px-5 py-5 sm:px-6"><h2 className="font-bold text-slate-950">Follow-ups</h2><p className="mt-1 text-xs text-slate-400">Outstanding patient actions</p></div><div className="p-5 sm:p-6">{followUps.length === 0 ? <div className="grid min-h-40 place-items-center text-sm text-slate-400">No follow-ups due</div> : <div className="space-y-3">{followUps.map((followUp) => <article key={followUp.id} className="flex items-center gap-4 rounded-xl border border-slate-100 p-4"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-amber-50 text-amber-700"><Clock3 size={18} /></span><div className="min-w-0 flex-1"><p className="truncate text-sm font-bold text-slate-800">{followUp.title}</p><p className="mt-1 text-xs text-slate-400">Due {new Date(followUp.due_at).toLocaleString()}</p></div><span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-bold capitalize text-slate-600">{followUp.priority}</span></article>)}</div>}</div></section>
        </div>

        <aside className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm"><div className="flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-violet-50 text-violet-700"><Plus size={18} /></span><div><h2 className="font-bold text-slate-950">Schedule appointment</h2><p className="mt-1 text-xs text-slate-400">Create a care visit</p></div></div><form onSubmit={createAppointment} className="mt-6 space-y-4"><label className="block text-sm font-semibold text-slate-700">Client ID<input required value={clientId} onChange={(event) => setClientId(event.target.value)} placeholder="Client UUID" className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><label className="block text-sm font-semibold text-slate-700">Date and time<input required type="datetime-local" value={scheduledAt} onChange={(event) => setScheduledAt(event.target.value)} className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><label className="block text-sm font-semibold text-slate-700">Reason<textarea value={reason} onChange={(event) => setReason(event.target.value)} rows={4} placeholder="Visit reason or notes" className="mt-2 w-full resize-none rounded-xl border border-slate-200 px-4 py-3 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><button type="submit" disabled={creating} className="h-12 w-full rounded-xl bg-emerald-700 text-sm font-bold text-white shadow-lg shadow-emerald-700/15 hover:bg-emerald-800 disabled:opacity-60">{creating ? "Scheduling…" : "Schedule appointment"}</button></form></aside>
      </div>
    </AppShell>
  );
}
