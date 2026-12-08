"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ApiClientError, apiRequest } from "@/lib/api";
import { getToken, organizationHeaders } from "@/lib/auth";
import AppShell from "@/components/app-shell";

type Client = {
  id: string;
  name: string;
  age: number;
  email?: string | null;
  phone?: string | null;
  external_reference?: string | null;
};

export default function ClientsPage() {
  const router = useRouter();
  const [search, setSearch] = useState("");
  const [name, setName] = useState("");
  const [age, setAge] = useState("");
  const [email, setEmail] = useState("");
  const [clients, setClients] = useState<Client[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
  }, [router]);

  async function searchClients(event?: FormEvent) {
    event?.preventDefault();
    if (!search.trim()) {
      setError("Enter a client name to search.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const result = await apiRequest<Client[]>(`/clients?name=${encodeURIComponent(search.trim())}`, {
        headers: organizationHeaders(),
      });
      setClients(result);
    } catch (caught) {
      setError(caught instanceof ApiClientError ? caught.message : "Unable to search clients.");
    } finally {
      setLoading(false);
    }
  }

  async function createClient(event: FormEvent) {
    event.preventDefault();
    setCreating(true);
    setError("");
    try {
      const client = await apiRequest<Client>("/clients", {
        method: "POST",
        headers: organizationHeaders(),
        body: JSON.stringify({ name, age: Number(age), email: email || undefined }),
      });
      setName("");
      setAge("");
      setEmail("");
      setClients((current) => [client, ...current]);
    } catch (caught) {
      setError(caught instanceof ApiClientError ? caught.message : "Unable to create client.");
    } finally {
      setCreating(false);
    }
  }

  return (
    <AppShell title="Clients" subtitle="Search and register patients">
      {error && <div role="alert" className="mb-6 rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}

      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
          <div className="border-b border-slate-100 p-5 sm:p-6">
            <form onSubmit={searchClients} className="flex flex-col gap-3 sm:flex-row">
              <div className="relative min-w-0 flex-1"><input aria-label="Search client name" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search clients by name" className="h-12 w-full rounded-xl border border-slate-200 pl-4 pr-4 text-sm outline-none transition placeholder:text-slate-400 focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></div>
              <button type="submit" className="h-12 rounded-xl bg-slate-950 px-5 text-sm font-bold text-white transition hover:bg-emerald-800">Search clients</button>
            </form>
          </div>

          <div className="p-5 sm:p-6">
            {loading ? (
              <div className="grid min-h-72 place-items-center text-sm text-slate-400">Searching client records…</div>
            ) : clients.length === 0 ? (
              <div className="grid min-h-72 place-items-center text-center"><div><span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-slate-100 text-slate-400">CC</span><p className="mt-4 font-bold text-slate-700">No client results</p><p className="mt-1 text-sm text-slate-400">Search for a name or register a new client.</p></div></div>
            ) : (
              <div className="divide-y divide-slate-100">
                {clients.map((client) => (
                  <article key={client.id} className="group flex items-center justify-between gap-4 py-4">
                    <div className="flex min-w-0 items-center gap-4"><span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-emerald-50 text-sm font-bold text-emerald-700">{client.name.split(" ").map((part) => part[0]).join("").slice(0,2).toUpperCase()}</span><div className="min-w-0"><p className="truncate font-bold text-slate-950">{client.name}</p><p className="mt-1 truncate text-sm text-slate-500">Age {client.age}{client.email ? ` · ${client.email}` : ""}</p></div></div>
                    <Link href={`/clients/${client.id}`} className="shrink-0 rounded-lg border border-slate-200 px-3 py-2 text-sm font-bold text-slate-600 transition group-hover:border-emerald-200 group-hover:text-emerald-700">Open</Link>
                  </article>
                ))}
              </div>
            )}
          </div>
        </section>

        <aside className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-bold text-slate-950">Register client</h2><p className="mt-1 text-sm text-slate-500">Add a new person to this workspace.</p>
          <form onSubmit={createClient} className="mt-6 space-y-4">
            <label className="block text-sm font-semibold text-slate-700">Full name<input required value={name} onChange={(event) => setName(event.target.value)} placeholder="Client name" className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label>
            <div className="grid grid-cols-2 gap-3"><label className="block text-sm font-semibold text-slate-700">Age<input required type="number" min="0" max="150" value={age} onChange={(event) => setAge(event.target.value)} placeholder="Age" className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label><label className="block text-sm font-semibold text-slate-700">Email <span className="font-normal text-slate-400">optional</span><input type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="Email" className="mt-2 h-12 w-full rounded-xl border border-slate-200 px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label></div>
            <button type="submit" disabled={creating} className="h-12 w-full rounded-xl bg-emerald-700 text-sm font-bold text-white shadow-lg shadow-emerald-700/15 transition hover:bg-emerald-800 disabled:opacity-60">{creating ? "Registering…" : "Register client"}</button>
          </form>
        </aside>
      </div>
    </AppShell>
  );
}
