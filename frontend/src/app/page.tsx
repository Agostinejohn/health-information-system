"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function Home() {
  const router = useRouter();

  useEffect(() => {
    router.replace(localStorage.getItem("his.accessToken") ? "/organizations" : "/login");
  }, [router]);

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-100 text-sm text-slate-600">
      Opening workspace…
    </main>
  );
}
