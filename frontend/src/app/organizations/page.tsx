"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiClientError, apiRequest } from "@/lib/api";
import { getOrganizationId, getToken, saveOrganizationId, organizationHeaders } from "@/lib/auth";
import AppShell from "@/components/app-shell";

type Organization = { id: string; name: string; status: string };

export default function OrganizationsPage() {
  const router = useRouter();
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [name, setName] = useState("");
  const [selectedId, setSelectedId] = useState(() =>
    typeof window === "undefined" ? "" : getOrganizationId() || "",
  );
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }

    let cancelled = false;

    async function load() {
      try {
        const result = await apiRequest<Organization[]>("/organizations", { headers: organizationHeaders() });
        if (!cancelled) setOrganizations(result);
      } catch (caught) {
        if (!cancelled) {
          setError(caught instanceof ApiClientError ? caught.message : "Unable to load organizations.");
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [router]);

  async function createOrganization(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreating(true);
    setError("");
    try {
      const organization = await apiRequest<Organization>("/organizations", {
        method: "POST",
        headers: organizationHeaders(),
        body: JSON.stringify({ name }),
      });
      setName("");
      setOrganizations((current) => [...current, organization]);
      chooseOrganization(organization.id);
    } catch (caught) {
      setError(caught instanceof ApiClientError ? caught.message : "Unable to create organization.");
    } finally {
      setCreating(false);
    }
  }

  function chooseOrganization(id: string) {
    saveOrganizationId(id);
    setSelectedId(id);
  }

  return (
    <AppShell title="Organizations" subtitle="Choose or create a workspace">
      {error && <div role="alert" className="mb-6 rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm sm:p-6">
          <div className="flex items-start justify-between"><div><h2 className="text-lg font-bold text-slate-950">Your workspaces</h2><p className="mt-1 text-sm text-slate-500">Select an organization to manage its records.</p></div><span className="rounded-full bg-slate-100 px-3 py-1.5 text-xs font-bold text-slate-600">{organizations.length} total</span></div>

          {loading ? (
            <div className="mt-6 grid min-h-48 place-items-center rounded-xl border border-dashed border-slate-200 text-sm text-slate-400">Loading organizations…</div>
          ) : organizations.length === 0 ? (
            <div className="mt-6 grid min-h-48 place-items-center rounded-xl border border-dashed border-slate-200 text-center"><div><p className="font-bold text-slate-700">No organization yet</p><p className="mt-1 text-sm text-slate-400">Create your first workspace to begin.</p></div></div>
          ) : (
            <div className="mt-5 grid gap-3 sm:grid-cols-2">
              {organizations.map((organization) => (
                <button key={organization.id} onClick={() => chooseOrganization(organization.id)} className={`relative rounded-2xl border p-5 text-left transition ${selectedId === organization.id ? "border-emerald-600 bg-emerald-50/60 shadow-[0_8px_30px_rgba(16,185,129,.08)]" : "border-slate-200 hover:border-emerald-200 hover:bg-slate-50"}`}>
                  <div className="flex items-start gap-4"><span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl text-sm font-bold ${selectedId === organization.id ? "bg-emerald-700 text-white" : "bg-slate-100 text-slate-700"}`}>{organization.name.slice(0, 2).toUpperCase()}</span><div className="min-w-0"><p className="truncate font-bold text-slate-950">{organization.name}</p><p className="mt-1 text-xs font-medium uppercase tracking-wide text-slate-400">Active workspace</p></div></div>
                  {selectedId === organization.id && <span className="mt-5 inline-flex rounded-full bg-emerald-700 px-2.5 py-1 text-[11px] font-bold text-white">Selected</span>}
                </button>
              ))}
            </div>
          )}

          {selectedId && <button onClick={() => router.push("/dashboard")} className="mt-6 h-11 w-full rounded-xl bg-slate-950 px-5 text-sm font-bold text-white transition hover:bg-emerald-800">Open selected workspace</button>}
        </section>

        <aside className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-bold text-slate-950">Create organization</h2><p className="mt-1 text-sm text-slate-500">Set up a new care workspace.</p>
          <form onSubmit={createOrganization} className="mt-6 space-y-4"><label className="block text-sm font-semibold text-slate-700">Organization name<input required minLength={2} maxLength={120} value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Central Health Clinic" className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><button type="submit" disabled={creating} className="h-12 w-full rounded-xl bg-emerald-700 text-sm font-bold text-white shadow-lg shadow-emerald-700/15 transition hover:bg-emerald-800 disabled:opacity-60">{creating ? "Creating…" : "Create organization"}</button></form>
        </aside>
      </div>
    </AppShell>
  );
}
