"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BookOpen,
  BrainCircuit,
  Cpu,
  FileCheck2,
  FileText,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
  Sparkles,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { apiFetch } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/", label: "Command Center", icon: LayoutDashboard },
  { href: "/courses", label: "Courses & Syllabus", icon: BookOpen },
  { href: "/questions", label: "Question Bank & AI", icon: BrainCircuit },
  { href: "/blueprints", label: "Paper Blueprints", icon: Layers },
  { href: "/papers", label: "Paper Generator", icon: FileCheck2 },
  { href: "/templates", label: "DOCX Templates", icon: FileText },
  { href: "/audit", label: "Audit & AI Settings", icon: ShieldCheck },
];

export function AppShell({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [aiMode, setAiMode] = useState<string>("auto");

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    if (!user) return;
    apiFetch<{ ai_provider_mode: string; has_gemini_key: boolean; has_openai_key: boolean }>(
      "/settings/ai"
    )
      .then((s) => {
        if (s.ai_provider_mode === "gemini" && s.has_gemini_key) setAiMode("Gemini LLM");
        else if (s.ai_provider_mode === "openai" && s.has_openai_key) setAiMode("OpenAI GPT");
        else if (s.ai_provider_mode === "auto" && s.has_gemini_key) setAiMode("Gemini Auto");
        else if (s.ai_provider_mode === "auto" && s.has_openai_key) setAiMode("OpenAI Auto");
        else setAiMode("Local Neural NLP");
      })
      .catch(() => setAiMode("Local Neural NLP"));
  }, [user]);

  if (loading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center neural-grid">
        <div className="ai-glass rounded-2xl p-8 flex flex-col items-center gap-4">
          <div className="w-12 h-12 rounded-2xl bg-gradient-to-tr from-violet-600 to-cyan-400 flex items-center justify-center animate-pulse">
            <Sparkles className="w-6 h-6 text-white" />
          </div>
          <p className="text-sm text-slate-300 font-mono tracking-wider">
            INITIALIZING SYNAPSE NEURAL ENGINE...
          </p>
        </div>
      </div>
    );
  }

  const roleColors: Record<string, string> = {
    admin: "bg-fuchsia-500/15 text-fuchsia-300 border-fuchsia-500/30",
    faculty: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
    reviewer: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  };

  const SidebarBody = () => (
    <div className="flex flex-col h-full">
      <div className="px-5 py-6 border-b border-white/10">
        <Link href="/" className="flex items-center gap-3 group">
          <div className="relative w-10 h-10 rounded-xl bg-gradient-to-br from-violet-600 via-indigo-600 to-cyan-400 flex items-center justify-center shadow-lg shadow-violet-600/30 group-hover:scale-105 transition">
            <BrainCircuit className="w-5 h-5 text-white" />
            <span className="absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full bg-emerald-400 border-2 border-[#080d1c]" />
          </div>
          <div>
            <div
              className="font-bold text-base tracking-tight text-white"
              style={{ fontFamily: "var(--font-space)" }}
            >
              SynapseExam <span className="text-cyan-400">AI</span>
            </div>
            <div className="text-[11px] font-mono text-slate-400">
              Academic Paper Studio
            </div>
          </div>
        </Link>
      </div>

      <nav className="flex-1 px-3 py-5 space-y-1.5 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active =
            item.href === "/"
              ? pathname === "/"
              : pathname.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                active
                  ? "bg-gradient-to-r from-violet-600/25 via-indigo-500/20 to-cyan-500/15 text-white border border-violet-400/30 shadow-sm shadow-violet-500/10"
                  : "text-slate-400 hover:text-slate-100 hover:bg-white/5 border border-transparent"
              }`}
            >
              <Icon
                className={`w-4 h-4 shrink-0 ${
                  active ? "text-cyan-300" : "text-slate-400"
                }`}
              />
              <span>{item.label}</span>
              {active && (
                <span className="ml-auto w-1.5 h-1.5 rounded-full bg-cyan-400 shadow-[0_0_8px_#22d3ee]" />
              )}
            </Link>
          );
        })}
      </nav>

      <div className="p-4 border-t border-white/10 space-y-3">
        <div className="rounded-xl bg-slate-900/80 border border-cyan-500/20 p-3">
          <div className="flex items-center justify-between text-[11px] font-mono text-cyan-300 mb-1">
            <span className="flex items-center gap-1.5">
              <Cpu className="w-3.5 h-3.5" /> AI ENGINE
            </span>
            <span className="flex items-center gap-1 text-emerald-400">
              <Activity className="w-3 h-3 animate-pulse" /> ONLINE
            </span>
          </div>
          <div className="text-xs font-medium text-slate-200">{aiMode}</div>
        </div>

        <div className="flex items-center justify-between gap-2 bg-white/[0.03] border border-white/10 rounded-xl p-3">
          <div className="min-w-0">
            <div className="text-xs font-semibold text-white truncate">
              {user.name}
            </div>
            <div className="flex items-center gap-1.5 mt-1">
              <span
                className={`text-[10px] font-mono uppercase px-2 py-0.5 rounded-full border ${
                  roleColors[user.role] || roleColors.faculty
                }`}
              >
                {user.role}
              </span>
            </div>
          </div>
          <button
            onClick={() => {
              logout();
              router.push("/login");
            }}
            title="Sign out"
            className="p-2 rounded-lg text-slate-400 hover:text-rose-300 hover:bg-rose-500/10 transition"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex neural-grid">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-68 shrink-0 border-r border-white/10 bg-[#070b18]/90 backdrop-blur-xl sticky top-0 h-screen">
        <SidebarBody />
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative w-72 bg-[#070b18] border-r border-white/15 h-full z-10">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute top-4 right-4 p-2 text-slate-400 hover:text-white"
            >
              <X className="w-5 h-5" />
            </button>
            <SidebarBody />
          </div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 border-b border-white/10 bg-[#060913]/80 backdrop-blur-xl px-5 lg:px-8 py-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <button
                onClick={() => setMobileOpen(true)}
                className="lg:hidden p-2 rounded-xl bg-white/5 border border-white/10 text-slate-200"
              >
                <Menu className="w-5 h-5" />
              </button>
              <div>
                <h1
                  className="text-xl lg:text-2xl font-bold tracking-tight text-white flex items-center gap-2"
                  style={{ fontFamily: "var(--font-space)" }}
                >
                  {title}
                </h1>
                {subtitle && (
                  <p className="text-xs lg:text-sm text-slate-400 mt-0.5">
                    {subtitle}
                  </p>
                )}
              </div>
            </div>
            {actions && <div className="flex items-center gap-2.5">{actions}</div>}
          </div>
        </header>

        <main className="flex-1 p-5 lg:p-8 max-w-[1600px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
