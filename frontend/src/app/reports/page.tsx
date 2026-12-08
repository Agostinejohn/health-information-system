"use client";

import { FormEvent, useEffect, useState } from "react";
import { BarChart3, Download, FileSpreadsheet, TrendingUp } from "lucide-react";
import AppShell from "@/components/app-shell";
import { ApiClientError, apiRequest } from "@/lib/api";
import { getToken, organizationHeaders } from "@/lib/auth";

type Dashboard = { active_clients: number; active_enrollments: number; upcoming_appointments: number; overdue_follow_ups: number; open_referrals: number; service_deliveries: number; corrected_service_deliveries: number };
type ProgramSummary = { program_id: string; name: string; status: string; capacity?: number; active_enrollments: number; service_deliveries: number; overdue_follow_ups: number };
type ExportResult = { id: string; report_type: string; status: string; file_name: string; record_count: number; csv: string };

export default function ReportsPage() {
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [programs, setPrograms] = useState<ProgramSummary[]>([]);
  const [reportType, setReportType] = useState("clients");
  const [latestExport, setLatestExport] = useState<ExportResult | null>(null);
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    if (!getToken()) return;
    Promise.all([
      apiRequest<Dashboard>("/reports/dashboard", { headers: organizationHeaders() }),
      apiRequest<ProgramSummary[]>("/reports/programs", { headers: organizationHeaders() }),
    ]).then(([dashboardResult, programResult]) => { setDashboard(dashboardResult); setPrograms(programResult); })
      .catch((caught) => setError(caught instanceof ApiClientError ? caught.message : "Unable to load reports."));
  }, []);

  async function createExport(event: FormEvent) {
    event.preventDefault();
    setExporting(true); setError("");
    try {
      const result = await apiRequest<ExportResult>("/reports/exports", {
        method: "POST", headers: organizationHeaders(),
        body: JSON.stringify({ report_type: reportType }),
      });
      setLatestExport(result);
    } catch (caught) { setError(caught instanceof ApiClientError ? caught.message : "Unable to create report export."); }
    finally { setExporting(false); }
  }

  function downloadCsv() {
    if (!latestExport) return;
    const blob = new Blob([latestExport.csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = latestExport.file_name;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  const metrics = [
    ["Active clients", dashboard?.active_clients], ["Active enrollments", dashboard?.active_enrollments],
    ["Upcoming visits", dashboard?.upcoming_appointments], ["Overdue follow-ups", dashboard?.overdue_follow_ups],
  ];

  return (
    <AppShell title="Reports" subtitle="Operational metrics and exports">
      {error && <div role="alert" className="mb-6 rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {metrics.map(([label, value], index) => <article key={String(label)} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm"><div className="flex items-start justify-between"><div><p className="text-sm font-semibold text-slate-500">{label}</p><p className="mt-3 text-3xl font-bold text-slate-950">{value ?? "—"}</p></div><span className={`grid h-11 w-11 place-items-center rounded-xl ${index % 2 ? "bg-emerald-50 text-emerald-700" : "bg-violet-50 text-violet-700"}`}>{index % 2 ? <TrendingUp size={20} /> : <BarChart3 size={20} />}</span></div></article>)}
      </section>

      <div className="mt-6 grid gap-6 xl:grid-cols-[1fr_380px]">
        <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
          <div className="border-b border-slate-100 px-5 py-5 sm:px-6"><h2 className="font-bold text-slate-950">Program performance</h2><p className="mt-1 text-xs text-slate-400">Enrollment and service activity by program</p></div>
          {programs.length === 0 ? <div className="grid min-h-72 place-items-center text-sm text-slate-400">No program reporting data</div> : <div className="overflow-x-auto"><table className="w-full text-left"><thead className="border-b border-slate-100 bg-slate-50/70 text-[11px] uppercase tracking-wide text-slate-400"><tr><th className="px-6 py-3 font-bold">Program</th><th className="px-4 py-3 font-bold">Status</th><th className="px-4 py-3 font-bold">Enrollments</th><th className="px-4 py-3 font-bold">Deliveries</th><th className="px-6 py-3 font-bold">Overdue</th></tr></thead><tbody className="divide-y divide-slate-100">{programs.map((program) => <tr key={program.program_id}><td className="px-6 py-4 text-sm font-bold text-slate-800">{program.name}</td><td className="px-4 py-4"><span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-bold capitalize text-slate-600">{program.status}</span></td><td className="px-4 py-4 text-sm text-slate-600">{program.active_enrollments}</td><td className="px-4 py-4 text-sm text-slate-600">{program.service_deliveries}</td><td className="px-6 py-4 text-sm text-slate-600">{program.overdue_follow_ups}</td></tr>)}</tbody></table></div>}</section>

        <aside className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><FileSpreadsheet size={18} /></span><div><h2 className="font-bold text-slate-950">Create CSV export</h2><p className="mt-1 text-xs text-slate-400">Generate a downloadable report</p></div></div>
          <form onSubmit={createExport} className="mt-6 space-y-4"><label className="block text-sm font-semibold text-slate-700">Report type<select value={reportType} onChange={(event) => setReportType(event.target.value)} className="mt-2 h-12 w-full rounded-xl border border-slate-200 bg-white px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10"><option value="clients">Active clients</option><option value="enrollments">Program enrollments</option><option value="service-deliveries">Service deliveries</option></select></label><button type="submit" disabled={exporting} className="h-12 w-full rounded-xl bg-emerald-700 text-sm font-bold text-white shadow-lg shadow-emerald-700/15 hover:bg-emerald-800 disabled:opacity-60">{exporting ? "Generating…" : "Generate export"}</button></form>
          {latestExport && <div className="mt-5 rounded-xl border border-emerald-100 bg-emerald-50 p-4"><p className="text-sm font-bold text-emerald-900">Export ready</p><p className="mt-1 text-xs text-emerald-700">{latestExport.record_count} records · {latestExport.file_name}</p><button onClick={downloadCsv} className="mt-4 flex h-10 w-full items-center justify-center gap-2 rounded-lg bg-white text-sm font-bold text-emerald-800 shadow-sm"><Download size={16} />Download CSV</button></div>}
        </aside>
      </div>
    </AppShell>
  );
}
