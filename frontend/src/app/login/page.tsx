"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, HeartPulse, ShieldCheck, Stethoscope } from "lucide-react";
import { ApiClientError, apiRequest } from "@/lib/api";
import { LoginResponse, saveSession } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const session = await apiRequest<LoginResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      saveSession(session);
      router.push("/organizations");
    } catch (caught) {
      setError(caught instanceof ApiClientError ? caught.message : "Unable to sign in.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen bg-[#edf4f1] lg:grid lg:grid-cols-[1.08fr_0.92fr]">
      <section className="relative hidden overflow-hidden bg-[#0c4a3a] lg:flex lg:flex-col lg:justify-between">
        <div className="absolute inset-0 opacity-20" style={{ backgroundImage: "radial-gradient(circle at 20% 20%, #72d5ad 0, transparent 26%), radial-gradient(circle at 80% 70%, #72d5ad 0, transparent 24%)" }} />
        <div className="relative flex items-center gap-3 px-12 py-10 text-white">
          <span className="grid h-11 w-11 place-items-center rounded-2xl bg-white/10 ring-1 ring-white/20"><Stethoscope size={23} /></span>
          <div><p className="font-bold">CareConnect</p><p className="text-xs uppercase tracking-[0.18em] text-emerald-100/70">Health system</p></div>
        </div>
        <div className="relative max-w-xl px-12 pb-16">
          <p className="mb-5 text-sm font-bold uppercase tracking-[0.22em] text-emerald-200">Connected care</p>
          <h1 className="text-5xl font-bold leading-[1.08] tracking-tight text-white">Better coordination for every patient journey.</h1>
          <p className="mt-6 max-w-lg text-lg leading-8 text-emerald-50/75">Bring clients, programs, appointments, and clinical follow-ups into one secure workspace.</p>
          <div className="mt-10 grid grid-cols-2 gap-4">
            <div className="rounded-2xl border border-white/10 bg-white/[0.07] p-5 backdrop-blur"><ShieldCheck className="text-emerald-300" size={21} /><p className="mt-3 text-sm font-bold text-white">Tenant-secure</p><p className="mt-1 text-xs leading-5 text-emerald-50/60">Organization-isolated records</p></div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.07] p-5 backdrop-blur"><HeartPulse className="text-emerald-300" size={21} /><p className="mt-3 text-sm font-bold text-white">Care-focused</p><p className="mt-1 text-xs leading-5 text-emerald-50/60">Designed for daily operations</p></div>
          </div>
        </div>
      </section>

      <section className="flex min-h-screen items-center justify-center px-5 py-12 sm:px-10">
        <div className="w-full max-w-[430px]">
          <div className="mb-10 flex items-center gap-3 lg:hidden"><span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-700 text-white"><Stethoscope size={20} /></span><p className="font-bold text-slate-950">CareConnect</p></div>
          <p className="text-sm font-bold text-emerald-700">Welcome back</p>
          <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-950">Sign in to your workspace</h2>
          <p className="mt-3 text-sm leading-6 text-slate-500">Use your organization account to continue.</p>

          <form onSubmit={handleSubmit} className="mt-8 space-y-5">
            <label className="block text-sm font-semibold text-slate-700">Email address<input type="email" required autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@organization.org" className="mt-2 h-12 w-full rounded-xl border border-slate-200 bg-white px-4 text-sm font-normal outline-none transition placeholder:text-slate-400 focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label>
            <label className="block text-sm font-semibold text-slate-700">Password<input type="password" required autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" className="mt-2 h-12 w-full rounded-xl border border-slate-200 bg-white px-4 text-sm font-normal outline-none transition placeholder:text-slate-400 focus:border-emerald-600 focus:ring-4 focus:ring-emerald-600/10" /></label>
            {error && <div role="alert" className="rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
            <button type="submit" disabled={submitting} className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-emerald-700 text-sm font-bold text-white shadow-lg shadow-emerald-700/15 transition hover:bg-emerald-800 disabled:opacity-60">{submitting ? "Signing in…" : <>Sign in <ArrowRight size={17} /></>}</button>
          </form>
          <p className="mt-8 text-center text-sm text-slate-500">New to CareConnect? <Link href="/register" className="font-bold text-emerald-700 hover:text-emerald-800">Create an account</Link></p>
        </div>
      </section>
    </main>
  );
}
