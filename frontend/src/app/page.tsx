"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BookOpen,
  BrainCircuit,
  CheckCircle2,
  FileCheck2,
  FileText,
  Layers,
  ShieldAlert,
  Sparkles,
  Zap,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, AuditLogItem, Course, QuestionPaper } from "@/lib/api";
import { StatusBadge } from "@/components/StatusBadge";

interface DashboardStats {
  counts: {
    courses: number;
    questions: number;
    approved_questions: number;
    invalid_questions: number;
    blueprints: number;
    papers: number;
    templates: number;
  };
  question_status: Record<string, number>;
  bloom_distribution: Record<string, number>;
  paper_status: Record<string, number>;
}

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Course & Syllabus",
    desc: "Define COs, Units & Topics",
    href: "/courses",
    icon: BookOpen,
  },
  {
    step: "02",
    title: "Question & AI Audit",
    desc: "9-check validation & Bloom NLP",
    href: "/questions",
    icon: BrainCircuit,
  },
  {
    step: "03",
    title: "Duplicate Vector Scan",
    desc: "Exact + Semantic cosine check",
    href: "/questions",
    icon: Activity,
  },
  {
    step: "04",
    title: "Blueprint Pattern",
    desc: "Part A/B/C marks & CO matrix",
    href: "/blueprints",
    icon: Layers,
  },
  {
    step: "05",
    title: "Generate & Preview",
    desc: "Quality dashboard & inline edit",
    href: "/papers",
    icon: FileCheck2,
  },
  {
    step: "06",
    title: "DOCX & PDF Export",
    desc: "University template formatting",
    href: "/templates",
    icon: FileText,
  },
];

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [courses, setCourses] = useState<Course[]>([]);
  const [papers, setPapers] = useState<QuestionPaper[]>([]);
  const [logs, setLogs] = useState<AuditLogItem[]>([]);

  useEffect(() => {
    Promise.all([
      apiFetch<DashboardStats>("/dashboard/stats"),
      apiFetch<Course[]>("/courses"),
      apiFetch<QuestionPaper[]>("/papers"),
      apiFetch<AuditLogItem[]>("/audit?limit=6"),
    ])
      .then(([s, c, p, l]) => {
        setStats(s);
        setCourses(c);
        setPapers(p);
        setLogs(l);
      })
      .catch(console.error);
  }, []);

  const bloomEntries = Object.entries(stats?.bloom_distribution || {});
  const maxBloom = Math.max(1, ...bloomEntries.map(([, v]) => v));

  return (
    <AppShell
      title="Neural Command Center"
      subtitle="AI-assisted academic quality control, validation telemetry, and examination pipeline"
      actions={
        <Link
          href="/papers"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 text-white text-xs font-semibold shadow-lg shadow-violet-600/25 hover:brightness-110 transition"
        >
          <Zap className="w-4 h-4" /> Generate Question Paper
        </Link>
      }
    >
      <div className="space-y-6">
        {/* KPI Telemetry Row */}
        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          {[
            {
              label: "Active Courses",
              value: stats?.counts.courses ?? "—",
              hint: "With CO & Unit syllabi",
              color: "text-cyan-300",
            },
            {
              label: "Question Bank",
              value: stats?.counts.questions ?? "—",
              hint: `${stats?.counts.approved_questions ?? 0} approved for papers`,
              color: "text-violet-300",
            },
            {
              label: "Flagged Invalid",
              value: stats?.counts.invalid_questions ?? "—",
              hint: "Ready for AI regeneration",
              color: "text-rose-300",
            },
            {
              label: "Blueprints",
              value: stats?.counts.blueprints ?? "—",
              hint: "Verified exam patterns",
              color: "text-indigo-300",
            },
            {
              label: "Generated Papers",
              value: stats?.counts.papers ?? "—",
              hint: "DOCX & PDF automated",
              color: "text-emerald-300",
            },
          ].map((kpi) => (
            <div key={kpi.label} className="ai-glass rounded-2xl p-5">
              <div className="text-xs font-mono uppercase tracking-wider text-slate-400">
                {kpi.label}
              </div>
              <div
                className={`text-3xl font-bold mt-2 ${kpi.color}`}
                style={{ fontFamily: "var(--font-space)" }}
              >
                {kpi.value}
              </div>
              <div className="text-[11px] text-slate-400 mt-1">{kpi.hint}</div>
            </div>
          ))}
        </div>

        {/* End-to-End Pipeline Visualizer */}
        <div className="ai-glass ai-glow-border rounded-2xl p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-cyan-300" />
              <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-200 font-mono">
                End-to-End AI Examination Pipeline
              </h2>
            </div>
            <span className="text-xs text-slate-400">
              Human-in-the-loop faculty governance enabled
            </span>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-6 gap-3">
            {WORKFLOW_STEPS.map((w) => {
              const Icon = w.icon;
              return (
                <Link
                  key={w.step}
                  href={w.href}
                  className="group rounded-xl bg-white/[0.03] hover:bg-violet-500/10 border border-white/10 hover:border-cyan-400/40 p-3.5 transition-all flex flex-col justify-between"
                >
                  <div>
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-[11px] font-mono text-cyan-300">
                        STEP {w.step}
                      </span>
                      <Icon className="w-4 h-4 text-slate-400 group-hover:text-cyan-300 transition" />
                    </div>
                    <div className="text-sm font-semibold text-white">
                      {w.title}
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      {w.desc}
                    </div>
                  </div>
                  <div className="mt-3 text-[11px] text-violet-300 flex items-center gap-1 opacity-80 group-hover:opacity-100">
                    Open <ArrowRight className="w-3 h-3" />
                  </div>
                </Link>
              );
            })}
          </div>
        </div>

        <div className="grid lg:grid-cols-12 gap-6">
          {/* Bloom Cognitive Distribution */}
          <div className="lg:col-span-5 ai-glass rounded-2xl p-6">
            <h3 className="text-sm font-semibold text-white mb-1">
              Bloom&apos;s Taxonomy Bank Telemetry
            </h3>
            <p className="text-xs text-slate-400 mb-5">
              Cognitive complexity spread across all stored questions
            </p>
            <div className="space-y-3.5">
              {[
                "Remember",
                "Understand",
                "Apply",
                "Analyze",
                "Evaluate",
                "Create",
              ].map((level) => {
                const count = stats?.bloom_distribution?.[level] || 0;
                const pct = Math.round((count / maxBloom) * 100);
                return (
                  <div key={level} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="text-slate-300 font-medium">{level}</span>
                      <span className="font-mono text-cyan-300">{count}</span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-900 overflow-hidden border border-white/5">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-violet-500 to-cyan-400 transition-all duration-500"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Courses & Recent Papers */}
          <div className="lg:col-span-7 space-y-6">
            <div className="ai-glass rounded-2xl p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold text-white">
                  Active Courses &amp; Question Readiness
                </h3>
                <Link
                  href="/courses"
                  className="text-xs text-cyan-300 hover:underline"
                >
                  Manage Courses
                </Link>
              </div>
              <div className="grid sm:grid-cols-2 gap-3">
                {courses.map((c) => (
                  <div
                    key={c.id}
                    className="rounded-xl bg-white/[0.03] border border-white/10 p-4"
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                        {c.course_code}
                      </span>
                      <span className="text-xs text-slate-400">
                        {c.total_marks} Marks • {c.duration_minutes}m
                      </span>
                    </div>
                    <div className="text-sm font-semibold text-white mt-2">
                      {c.course_name}
                    </div>
                    <div className="text-xs text-slate-400 mt-1">
                      {c.programme} • Sem {c.semester} • {c.academic_year}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <div className="ai-glass rounded-2xl p-6">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold text-white">
                  Recent Question Papers &amp; Audit Activity
                </h3>
                <Link
                  href="/audit"
                  className="text-xs text-cyan-300 hover:underline"
                >
                  Full Audit Trail
                </Link>
              </div>
              {papers.length > 0 ? (
                <div className="space-y-2 mb-4">
                  {papers.slice(0, 3).map((p) => (
                    <Link
                      key={p.id}
                      href={`/papers/${p.id}`}
                      className="flex items-center justify-between rounded-xl bg-white/[0.03] hover:bg-white/[0.06] border border-white/10 px-4 py-3 transition"
                    >
                      <div>
                        <div className="text-sm font-medium text-white">
                          {p.title}
                        </div>
                        <div className="text-xs text-slate-400">
                          v{p.version} • {p.academic_year}
                        </div>
                      </div>
                      <StatusBadge status={p.status} />
                    </Link>
                  ))}
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-white/15 p-4 text-xs text-slate-400 mb-4 flex items-center justify-between">
                  <span className="flex items-center gap-2">
                    <ShieldAlert className="w-4 h-4 text-amber-300" />
                    No papers generated yet. Launch Paper Generator to assemble one from CS501.
                  </span>
                  <Link
                    href="/papers"
                    className="text-cyan-300 font-semibold hover:underline"
                  >
                    Generate Now
                  </Link>
                </div>
              )}

              <div className="space-y-2">
                {logs.map((log) => (
                  <div
                    key={log.id}
                    className="flex items-center justify-between text-xs py-1.5 border-b border-white/5 last:border-0"
                  >
                    <div className="flex items-center gap-2 text-slate-300">
                      <CheckCircle2 className="w-3.5 h-3.5 text-violet-400" />
                      <span className="font-mono text-cyan-300">
                        {log.action}
                      </span>
                      <span className="text-slate-500">•</span>
                      <span>
                        {log.entity_type} #{log.entity_id}
                      </span>
                    </div>
                    <span className="text-slate-500 font-mono">
                      {log.performer_name || `User #${log.performed_by}`}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
