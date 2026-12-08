"use client";

import { FormEvent, useEffect, useState } from "react";
import { Activity, CalendarRange, Plus, Users } from "lucide-react";
import AppShell from "@/components/app-shell";
import { ApiClientError, apiRequest } from "@/lib/api";
import { getToken, organizationHeaders } from "@/lib/auth";

type Program = { id: string; name: string; description?: string; status: string; capacity?: number; start_date?: string; end_date?: string };

export default function ProgramsPage() {
  const [programs, setPrograms] = useState<Program[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState("active");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    if (!getToken()) return;
    apiRequest<Program[]>("/programs", { headers: organizationHeaders() }).then(setPrograms).catch((caught) => setError(caught instanceof ApiClientError ? caught.message : "Unable to load programs.")).finally(() => setLoading(false));
  }, []);

  async function createProgram(event: FormEvent) {
    event.preventDefault();
    setCreating(true); setError("");
    try {
      const program = await apiRequest<Program>("/programs", { method: "POST", headers: organizationHeaders(), body: JSON.stringify({ name, description: description || undefined, status }) });
      setPrograms((current) => [program, ...current]); setName(""); setDescription(""); setStatus("active");
    } catch (caught) { setError(caught instanceof ApiClientError ? caught.message : "Unable to create program."); }
    finally { setCreating(false); }
  }

  return (
    <AppShell title="Programs" subtitle="Manage health programs and capacity">
      {error && <div role="alert" className="mb-6 rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-5 sm:px-6"><div><h2 className="font-bold text-slate-950">Program directory</h2><p className="mt-1 text-xs text-slate-400">Active and historical health initiatives</p></div><button className="grid h-10 w-10 place-items-center rounded-xl bg-slate-950 text-white"><Plus size={18} /></button></div>
          {loading ? <div className="grid min-h-96 place-items-center text-sm text-slate-400">Loading programs…</div> : programs.length === 0 ? <div className="grid min-h-96 place-items-center text-center"><div><Activity className="mx-auto text-slate-300" size={28} /><p className="mt-4 font-bold text-slate-700">No programs created</p><p className="mt-1 text-sm text-slate-400">Create a program to begin enrollments.</p></div></div> : <div className="grid gap-4 p-5 sm:grid-cols-2 sm:p-6">{programs.map((program) => <article key={program.id} className="rounded-2xl border border-slate-200 p-5 transition hover:border-emerald-200 hover:shadow-sm"><div className="flex items-start justify-between"><span className="grid h-11 w-11 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><Activity size={19} /></span><span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-bold capitalize text-slate-600">{program.status}</span></div><h3 className="mt-5 font-bold text-slate-950">{program.name}</h3><p className="mt-2 min-h-10 text-sm leading-5 text-slate-400">{program.description || "No program description provided."}</p><div className="mt-5 flex items-center gap-4 border-t border-slate-100 pt-4 text-xs font-semibold text-slate-500"><span className="flex items-center gap-1.5"><Users size={14} />{program.capacity ?? "No"} capacity</span>{program.start_date && <span className="flex items-center gap-1.5"><CalendarRange size={14} />{program.start_date}</span>}</div></article>)}</div>}
        </section>

        <aside className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-bold text-slate-950">Create program</h2><p className="mt-1 text-sm text-slate-500">Set up a new care initiative.</p>
          <form onSubmit={createProgram} className="mt-6 space-y-4"><label className="block text-sm font-semibold text-slate-700">Program name<input required value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Maternal Health" className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><label className="block text-sm font-semibold text-slate-700">Description<textarea value={description} onChange={(event) => setDescription(event.target.value)} rows={4} placeholder="Describe the program objectives" className="mt-2 w-full resize-none rounded-xl border border-slate-200 px-4 py-3 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><label className="block text-sm font-semibold text-slate-700">Status<select value={status} onChange={(event) => setStatus(event.target.value)} className="mt-2 h-12 w-full rounded-xl border border-slate-200 bg-white px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10"><option value="active">Active</option><option value="draft">Draft</option><option value="paused">Paused</option></select></label><button type="submit" disabled={creating} className="h-12 w-full rounded-xl bg-emerald-700 text-sm font-bold text-white shadow-lg shadow-emerald-700/15 hover:bg-emerald-800 disabled:opacity-60">{creating ? "Creating…" : "Create program"}</button></form>
        </aside>
      </div>
    </AppShell>
  );
}
