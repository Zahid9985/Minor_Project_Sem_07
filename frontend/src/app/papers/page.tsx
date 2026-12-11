"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Download,
  FileCheck2,
  Sparkles,
  Trash2,
  Zap,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { StatusBadge } from "@/components/StatusBadge";
import {
  API_BASE,
  apiFetch,
  Course,
  PaperBlueprint,
  PaperTemplate,
  QuestionPaper,
} from "@/lib/api";

export default function PapersPage() {
  const router = useRouter();
  const [courses, setCourses] = useState<Course[]>([]);
  const [blueprints, setBlueprints] = useState<PaperBlueprint[]>([]);
  const [templates, setTemplates] = useState<PaperTemplate[]>([]);
  const [papers, setPapers] = useState<QuestionPaper[]>([]);

  const [courseId, setCourseId] = useState<number>(0);
  const [blueprintId, setBlueprintId] = useState<number>(0);
  const [templateId, setTemplateId] = useState<number>(0);
  const [academicYear, setAcademicYear] = useState("2026-27");
  const [title, setTitle] = useState("");
  const [allowAiGapFill, setAllowAiGapFill] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");

  const loadAll = async () => {
    const [cList, tList, pList] = await Promise.all([
      apiFetch<Course[]>("/courses"),
      apiFetch<PaperTemplate[]>("/templates"),
      apiFetch<QuestionPaper[]>("/papers"),
    ]);
    setCourses(cList);
    setTemplates(tList);
    setPapers(pList);
    if (cList.length > 0 && !courseId) {
      setCourseId(cList[0].id);
    }
    if (tList.length > 0 && !templateId) {
      setTemplateId(tList[0].id);
    }
  };

  useEffect(() => {
    loadAll().catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (!courseId) return;
    apiFetch<PaperBlueprint[]>(`/blueprints?course_id=${courseId}`).then(
      (bps) => {
        setBlueprints(bps);
        setBlueprintId(bps[0]?.id || 0);
      }
    );
  }, [courseId]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!courseId || !blueprintId) {
      setError("Select both a Course and a Paper Blueprint.");
      return;
    }
    setError("");
    setGenerating(true);
    try {
      const created = await apiFetch<QuestionPaper>("/papers/generate", {
        method: "POST",
        body: JSON.stringify({
          title: title || null,
          course_id: Number(courseId),
          blueprint_id: Number(blueprintId),
          template_id: templateId || null,
          academic_year: academicYear,
          allow_ai_gap_fill: allowAiGapFill,
        }),
      });
      router.push(`/papers/${created.id}`);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to generate paper"
      );
    } finally {
      setGenerating(false);
    }
  };

  const handleDelete = async (id: number) => {
    await apiFetch(`/papers/${id}`, { method: "DELETE" });
    await loadAll();
  };

  const courseMap = Object.fromEntries(courses.map((c) => [c.id, c]));

  return (
    <AppShell
      title="Automated Paper Generator"
      subtitle="Assemble balanced examination papers from your Approved Question Bank & Blueprint constraints"
    >
      {error && (
        <div className="mb-4 rounded-xl bg-rose-500/15 border border-rose-500/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Generator Card */}
        <form
          onSubmit={handleGenerate}
          className="lg:col-span-5 ai-glass ai-glow-border rounded-2xl p-6 space-y-4 h-fit"
        >
          <div className="flex items-center gap-2 text-sm font-bold text-white">
            <Zap className="w-4 h-4 text-cyan-300" /> Generate New Question
            Paper
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              Course
            </label>
            <select
              value={courseId}
              onChange={(e) => setCourseId(Number(e.target.value))}
              className="w-full px-3 py-2.5 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
            >
              {courses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.course_code} — {c.course_name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              Examination Blueprint
            </label>
            <select
              value={blueprintId}
              onChange={(e) => setBlueprintId(Number(e.target.value))}
              className="w-full px-3 py-2.5 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
            >
              {blueprints.length === 0 && (
                <option value={0}>No blueprints for this course</option>
              )}
              {blueprints.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.title} ({b.total_marks} Marks)
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1">
              University Document Template
            </label>
            <select
              value={templateId}
              onChange={(e) => setTemplateId(Number(e.target.value))}
              className="w-full px-3 py-2.5 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
            >
              {templates.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Academic Year
              </label>
              <input
                value={academicYear}
                onChange={(e) => setAcademicYear(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Custom Title (Optional)
              </label>
              <input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Auto-generated"
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
              />
            </div>
          </div>

          <label className="flex items-start gap-2.5 rounded-xl bg-violet-500/10 border border-violet-400/25 p-3 cursor-pointer">
            <input
              type="checkbox"
              checked={allowAiGapFill}
              onChange={(e) => setAllowAiGapFill(e.target.checked)}
              className="mt-0.5 accent-cyan-400"
            />
            <div className="text-xs">
              <div className="font-semibold text-violet-200 flex items-center gap-1">
                <Sparkles className="w-3.5 h-3.5 text-cyan-300" /> AI Smart
                Gap-Fill
              </div>
              <p className="text-slate-400 text-[11px] mt-0.5">
                Preferentially picks approved bank questions and uses validated
                AI generation only for missing blueprint slots.
              </p>
            </div>
          </label>

          <button
            type="submit"
            disabled={generating || !blueprintId}
            className="w-full py-3 rounded-xl bg-gradient-to-r from-violet-600 via-indigo-600 to-cyan-500 text-white text-xs font-semibold shadow-lg shadow-violet-600/25 hover:brightness-110 transition cursor-pointer disabled:opacity-50"
          >
            {generating
              ? "Assembling & Validating Paper..."
              : "Assemble Draft Question Paper"}
          </button>
        </form>

        {/* Papers List */}
        <div className="lg:col-span-7 space-y-3">
          <div className="text-xs font-mono uppercase tracking-wider text-slate-400">
            Generated Question Papers ({papers.length})
          </div>

          {papers.length === 0 ? (
            <div className="ai-glass rounded-2xl p-10 text-center text-sm text-slate-400">
              No question papers generated yet. Use the generator panel on the
              left to assemble your first university paper!
            </div>
          ) : (
            papers.map((p) => {
              const c = courseMap[p.course_id];
              return (
                <div
                  key={p.id}
                  className="ai-glass rounded-2xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                >
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-2">
                      <StatusBadge status={p.status} />
                      <span className="font-mono text-xs text-cyan-300">
                        {c?.course_code || `Course #${p.course_id}`}
                      </span>
                      <span className="font-mono text-[11px] text-slate-400">
                        v{p.version}
                      </span>
                    </div>
                    <div className="text-base font-semibold text-white">
                      {p.title}
                    </div>
                    <div className="text-xs text-slate-400">
                      Marks:{" "}
                      {p.validation_summary?.total_marks?.actual ?? "—"} /{" "}
                      {p.validation_summary?.total_marks?.expected ?? "—"} •
                      Questions:{" "}
                      {p.validation_summary?.question_count?.actual ?? "—"} /{" "}
                      {p.validation_summary?.question_count?.expected ?? "—"}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      href={`/papers/${p.id}`}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-gradient-to-r from-violet-600/30 to-cyan-500/30 border border-cyan-400/30 text-white text-xs font-semibold hover:brightness-110"
                    >
                      <FileCheck2 className="w-3.5 h-3.5" /> Preview &amp; Audit{" "}
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>

                    <a
                      href={`${API_BASE}/papers/${p.id}/download/docx`}
                      className="inline-flex items-center gap-1 px-2.5 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-slate-200 border border-white/10"
                    >
                      <Download className="w-3.5 h-3.5" /> DOCX
                    </a>

                    <a
                      href={`${API_BASE}/papers/${p.id}/download/pdf`}
                      className="inline-flex items-center gap-1 px-2.5 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-xs text-slate-200 border border-white/10"
                    >
                      <Download className="w-3.5 h-3.5" /> PDF
                    </a>

                    <button
                      onClick={() => handleDelete(p.id)}
                      className="p-2 rounded-xl text-slate-500 hover:text-rose-400"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </AppShell>
  );
}
