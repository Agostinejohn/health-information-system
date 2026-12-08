"use client";

import { FormEvent, useEffect, useState } from "react";
import { ClipboardCheck, FilePlus2, HeartPulse, Plus } from "lucide-react";
import AppShell from "@/components/app-shell";
import { ApiClientError, apiRequest } from "@/lib/api";
import { getToken, organizationHeaders } from "@/lib/auth";

type Template = { id: string; name: string; description?: string; versions: Array<{ id: string; version_number: number }> };
type Delivery = { id: string; client_id: string; service_type: string; outcome?: string; notes?: string; status: string; recorded_at: string };

export default function ServiceDeliveryPage() {
  const [templates, setTemplates] = useState<Template[]>([]);
  const [deliveries, setDeliveries] = useState<Delivery[]>([]);
  const [clientId, setClientId] = useState("");
  const [serviceType, setServiceType] = useState("");
  const [outcome, setOutcome] = useState("");
  const [notes, setNotes] = useState("");
  const [templateName, setTemplateName] = useState("");
  const [templateDescription, setTemplateDescription] = useState("");
  const [error, setError] = useState("");
  const [creatingDelivery, setCreatingDelivery] = useState(false);
  const [creatingTemplate, setCreatingTemplate] = useState(false);

  useEffect(() => {
    if (!getToken()) return;
    Promise.all([
      apiRequest<Template[]>("/assessment-templates", { headers: organizationHeaders() }),
      apiRequest<Delivery[]>("/service-deliveries", { headers: organizationHeaders() }),
    ]).then(([templateResult, deliveryResult]) => {
      setTemplates(templateResult);
      setDeliveries(deliveryResult);
    }).catch((caught) => setError(caught instanceof ApiClientError ? caught.message : "Unable to load service delivery data."));
  }, []);

  async function createDelivery(event: FormEvent) {
    event.preventDefault();
    setCreatingDelivery(true); setError("");
    try {
      const delivery = await apiRequest<Delivery>("/service-deliveries", {
        method: "POST", headers: organizationHeaders(),
        body: JSON.stringify({ client_id: clientId, service_type: serviceType, outcome: outcome || undefined, notes: notes || undefined, answers: {} }),
      });
      setDeliveries((current) => [delivery, ...current]);
      setClientId(""); setServiceType(""); setOutcome(""); setNotes("");
    } catch (caught) { setError(caught instanceof ApiClientError ? caught.message : "Unable to record service delivery."); }
    finally { setCreatingDelivery(false); }
  }

  async function createAssessmentTemplate(event: FormEvent) {
    event.preventDefault();
    setCreatingTemplate(true); setError("");
    try {
      const result = await apiRequest<{ id: string; name: string; version: { id: string; version_number: number } }>("/assessment-templates", {
        method: "POST", headers: organizationHeaders(),
        body: JSON.stringify({ name: templateName, description: templateDescription || undefined, definition: { fields: [] } }),
      });
      setTemplates((current) => [{ id: result.id, name: result.name, description: templateDescription, versions: [result.version] }, ...current]);
      setTemplateName(""); setTemplateDescription("");
    } catch (caught) { setError(caught instanceof ApiClientError ? caught.message : "Unable to create assessment template."); }
    finally { setCreatingTemplate(false); }
  }

  return (
    <AppShell title="Service delivery" subtitle="Record care services and assessments">
      {error && <div role="alert" className="mb-6 rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <div className="space-y-6">
          <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-5 sm:px-6"><div><h2 className="font-bold text-slate-950">Recorded deliveries</h2><p className="mt-1 text-xs text-slate-400">Services and clinical outcomes</p></div><span className="rounded-full bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-700">{deliveries.length} records</span></div>
            {deliveries.length === 0 ? <div className="grid min-h-60 place-items-center text-center"><div><ClipboardCheck className="mx-auto text-slate-300" size={28} /><p className="mt-4 font-bold text-slate-700">No services recorded</p><p className="mt-1 text-sm text-slate-400">Create the first delivery record.</p></div></div> : <div className="divide-y divide-slate-100 px-5 sm:px-6">{deliveries.map((delivery) => <article key={delivery.id} className="flex items-start gap-4 py-5"><span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><HeartPulse size={18} /></span><div className="min-w-0 flex-1"><div className="flex items-start justify-between gap-3"><div><p className="font-bold text-slate-800">{delivery.service_type}</p><p className="mt-1 text-xs text-slate-400">{new Date(delivery.recorded_at).toLocaleString()}</p></div><span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-bold capitalize text-slate-600">{delivery.status}</span></div>{delivery.outcome && <p className="mt-3 text-sm text-slate-600">Outcome: {delivery.outcome}</p>}{delivery.notes && <p className="mt-1 line-clamp-2 text-sm text-slate-400">{delivery.notes}</p>}</div></article>)}</div>}</section>

          <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm sm:p-6"><div className="flex items-center justify-between"><div><h2 className="font-bold text-slate-950">Assessment templates</h2><p className="mt-1 text-xs text-slate-400">Reusable service questionnaires</p></div><FilePlus2 size={20} className="text-slate-300" /></div>{templates.length === 0 ? <p className="mt-5 rounded-xl border border-dashed border-slate-200 p-5 text-sm text-slate-400">No templates available</p> : <div className="mt-5 grid gap-3 sm:grid-cols-2">{templates.map((template) => <article key={template.id} className="rounded-xl border border-slate-200 p-4"><p className="font-bold text-slate-800">{template.name}</p><p className="mt-1 text-xs text-slate-400">{template.description || "No description"}</p><p className="mt-3 text-[11px] font-bold uppercase tracking-wide text-emerald-700">{template.versions.length} version(s)</p></article>)}</div>}</section>
        </div>

        <aside className="space-y-6">
          <section className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm"><div className="flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><Plus size={18} /></span><div><h2 className="font-bold text-slate-950">Record a service</h2><p className="mt-1 text-xs text-slate-400">Add a delivery outcome</p></div></div><form onSubmit={createDelivery} className="mt-6 space-y-4"><label className="block text-sm font-semibold text-slate-700">Client ID<input required value={clientId} onChange={(event) => setClientId(event.target.value)} placeholder="Client UUID" className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><label className="block text-sm font-semibold text-slate-700">Service type<input required value={serviceType} onChange={(event) => setServiceType(event.target.value)} placeholder="e.g. Vaccination" className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><label className="block text-sm font-semibold text-slate-700">Outcome<input value={outcome} onChange={(event) => setOutcome(event.target.value)} placeholder="e.g. Completed" className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><label className="block text-sm font-semibold text-slate-700">Clinical notes<textarea value={notes} onChange={(event) => setNotes(event.target.value)} rows={3} className="mt-2 w-full resize-none rounded-xl border border-slate-200 px-4 py-3 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><button type="submit" disabled={creatingDelivery} className="h-12 w-full rounded-xl bg-emerald-700 text-sm font-bold text-white shadow-lg shadow-emerald-700/15 hover:bg-emerald-800 disabled:opacity-60">{creatingDelivery ? "Recording…" : "Record service"}</button></form></section>

          <section className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm"><h2 className="font-bold text-slate-950">New assessment template</h2><form onSubmit={createAssessmentTemplate} className="mt-5 space-y-4"><label className="block text-sm font-semibold text-slate-700">Template name<input required value={templateName} onChange={(event) => setTemplateName(event.target.value)} placeholder="Template name" className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><label className="block text-sm font-semibold text-slate-700">Description<textarea value={templateDescription} onChange={(event) => setTemplateDescription(event.target.value)} rows={2} className="mt-2 w-full resize-none rounded-xl border border-slate-200 px-4 py-3 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><button type="submit" disabled={creatingTemplate} className="h-12 w-full rounded-xl border border-slate-200 text-sm font-bold text-slate-700 hover:border-emerald-200 hover:text-emerald-700 disabled:opacity-60">{creatingTemplate ? "Creating…" : "Create template"}</button></form></section>
        </aside>
      </div>
    </AppShell>
  );
}
