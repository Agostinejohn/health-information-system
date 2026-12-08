"use client";

import { FormEvent, useEffect, useState } from "react";
import { Mail, ShieldCheck, UserPlus, Users } from "lucide-react";
import AppShell from "@/components/app-shell";
import { ApiClientError, apiRequest } from "@/lib/api";
import { getOrganizationId, getToken, organizationHeaders } from "@/lib/auth";

export default function TeamPage() {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("staff");
  const [invite, setInvite] = useState<{ email: string; role: string; expires_at: string } | null>(null);
  const [error, setError] = useState("");
  const [inviting, setInviting] = useState(false);

  useEffect(() => {
    if (!getToken()) return;
  }, []);

  async function sendInvite(event: FormEvent) {
    event.preventDefault();
    const organizationId = getOrganizationId();
    if (!organizationId) { setError("Select an organization before inviting members."); return; }
    setInviting(true); setError("");
    try {
      const result = await apiRequest<{ email: string; role: string; expires_at: string }>(`/organizations/${organizationId}/invitations`, {
        method: "POST", headers: organizationHeaders(), body: JSON.stringify({ email, role }),
      });
      setInvite(result); setEmail("");
    } catch (caught) { setError(caught instanceof ApiClientError ? caught.message : "Unable to create invitation."); }
    finally { setInviting(false); }
  }

  return (
    <AppShell title="Team" subtitle="Manage organization invitations and roles">
      {error && <div role="alert" className="mb-6 rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      <div className="grid gap-6 xl:grid-cols-[1fr_380px]">
        <section className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between"><div><h2 className="font-bold text-slate-950">Workspace access</h2><p className="mt-1 text-xs text-slate-400">Invite people to your organization</p></div><span className="grid h-11 w-11 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><Users size={20} /></span></div>
          <div className="mt-6 grid min-h-72 place-items-center rounded-xl border border-dashed border-slate-200 text-center"><div><span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-slate-100 text-slate-400"><ShieldCheck size={24} /></span><p className="mt-4 font-bold text-slate-700">Organization membership</p><p className="mt-1 max-w-sm text-sm text-slate-400">Invited users receive organization-specific roles and permissions after accepting.</p></div></div>
        </section>

        <aside className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm"><div className="flex items-center gap-3"><span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-50 text-emerald-700"><UserPlus size={18} /></span><div><h2 className="font-bold text-slate-950">Invite member</h2><p className="mt-1 text-xs text-slate-400">Send a 7-day invitation</p></div></div><form onSubmit={sendInvite} className="mt-6 space-y-4"><label className="block text-sm font-semibold text-slate-700">Email address<div className="relative"><Mail size={16} className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400" /><input type="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="member@organization.org" className="mt-2 h-12 w-full rounded-xl border border-slate-200 pl-11 pr-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></div></label><label className="block text-sm font-semibold text-slate-700">Role<select value={role} onChange={(event) => setRole(event.target.value)} className="mt-2 h-12 w-full rounded-xl border border-slate-200 bg-white px-4 text-sm font-normal outline-none focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10"><option value="staff">Staff</option><option value="doctor">Doctor</option><option value="manager">Manager</option><option value="admin">Administrator</option></select></label><button type="submit" disabled={inviting} className="h-12 w-full rounded-xl bg-emerald-700 text-sm font-bold text-white shadow-lg shadow-emerald-700/15 hover:bg-emerald-800 disabled:opacity-60">{inviting ? "Sending…" : "Create invitation"}</button></form>{invite && <div className="mt-5 rounded-xl border border-emerald-100 bg-emerald-50 p-4"><p className="text-sm font-bold text-emerald-900">Invitation created</p><p className="mt-1 text-xs text-emerald-700">{invite.email} · {invite.role}</p></div>}</aside>
      </div>
    </AppShell>
  );
}
