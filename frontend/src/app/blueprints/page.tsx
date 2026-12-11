"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Layers,
  Plus,
  Trash2,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  apiFetch,
  BloomLevel,
  BlueprintSection,
  Course,
  PaperBlueprint,
  QuestionType,
} from "@/lib/api";

const BLOOM_LEVELS: BloomLevel[] = [
  "Remember",
  "Understand",
  "Apply",
  "Analyze",
  "Evaluate",
  "Create",
];
const QUESTION_TYPES: QuestionType[] = [
  "Short",
  "Descriptive",
  "Numerical",
  "MCQ",
];

export default function BlueprintsPage() {
  const [courses, setCourses] = useState<Course[]>([]);
  const [courseId, setCourseId] = useState<number | null>(null);
  const [blueprints, setBlueprints] = useState<PaperBlueprint[]>([]);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");

  // Builder state
  const [title, setTitle] = useState("End Semester Pattern (70 Marks)");
  const [examType, setExamType] = useState("End Semester Examination");
  const [totalMarks, setTotalMarks] = useState(70);
  const [durationMinutes, setDurationMinutes] = useState(180);
  const [sections, setSections] = useState<BlueprintSection[]>([
    {
      name: "Part A",
      question_count: 5,
      marks_per_question: 2,
      optional_questions: 0,
      allowed_bloom_levels: ["Remember", "Understand"],
      co_distribution: {},
      unit_distribution: {},
      question_types: ["Short", "MCQ"],
      difficulty: null,
    },
    {
      name: "Part B",
      question_count: 6,
      marks_per_question: 5,
      optional_questions: 0,
      allowed_bloom_levels: ["Understand", "Apply", "Analyze"],
      co_distribution: {},
      unit_distribution: {},
      question_types: ["Descriptive", "Numerical"],
      difficulty: null,
    },
    {
      name: "Part C",
      question_count: 3,
      marks_per_question: 10,
      optional_questions: 0,
      allowed_bloom_levels: ["Analyze", "Evaluate", "Create"],
      co_distribution: {},
      unit_distribution: {},
      question_types: ["Descriptive", "Numerical"],
      difficulty: null,
    },
  ]);

  useEffect(() => {
    apiFetch<Course[]>("/courses").then((c) => {
      setCourses(c);
      if (c.length > 0) setCourseId(c[0].id);
    });
  }, []);

  const loadBlueprints = async (cid: number) => {
    const list = await apiFetch<PaperBlueprint[]>(
      `/blueprints?course_id=${cid}`
    );
    setBlueprints(list);
  };

  useEffect(() => {
    if (courseId) loadBlueprints(courseId).catch((e) => setError(e.message));
  }, [courseId]);

  const computedMarks = sections.reduce(
    (sum, s) => sum + s.question_count * s.marks_per_question,
    0
  );
  const marksMismatch = computedMarks !== totalMarks;

  const updateSection = (idx: number, patch: Partial<BlueprintSection>) => {
    setSections((prev) =>
      prev.map((s, i) => (i === idx ? { ...s, ...patch } : s))
    );
  };

  const toggleBloom = (idx: number, b: BloomLevel) => {
    const cur = sections[idx].allowed_bloom_levels;
    const next = cur.includes(b) ? cur.filter((x) => x !== b) : [...cur, b];
    updateSection(idx, { allowed_bloom_levels: next });
  };

  const toggleType = (idx: number, t: QuestionType) => {
    const cur = sections[idx].question_types;
    const next = cur.includes(t) ? cur.filter((x) => x !== t) : [...cur, t];
    updateSection(idx, { question_types: next });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!courseId) return;
    setError("");
    setBanner("");
    try {
      await apiFetch<PaperBlueprint>("/blueprints", {
        method: "POST",
        body: JSON.stringify({
          course_id: courseId,
          title,
          exam_type: examType,
          total_marks: Number(totalMarks),
          duration_minutes: Number(durationMinutes),
          structure: { sections },
        }),
      });
      setBanner("Blueprint saved and verified.");
      await loadBlueprints(courseId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save blueprint");
    }
  };

  const handleDelete = async (id: number) => {
    await apiFetch(`/blueprints/${id}`, { method: "DELETE" });
    if (courseId) await loadBlueprints(courseId);
  };

  return (
    <AppShell
      title="Paper Blueprint Architect"
      subtitle="Define formal university examination patterns with real-time marks verification & Bloom constraints"
    >
      {error && (
        <div className="mb-4 rounded-xl bg-rose-500/15 border border-rose-500/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}
      {banner && (
        <div className="mb-4 rounded-xl bg-emerald-500/15 border border-emerald-500/30 px-4 py-3 text-xs text-emerald-200">
          {banner}
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Blueprint Builder */}
        <form
          onSubmit={handleSave}
          className="lg:col-span-8 ai-glass ai-glow-border rounded-2xl p-6 space-y-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-bold text-white flex items-center gap-2">
              <Layers className="w-4 h-4 text-cyan-300" /> Blueprint Pattern
              Designer
            </h2>
            <div
              className={`px-3 py-1.5 rounded-xl text-xs font-mono flex items-center gap-2 border ${
                marksMismatch
                  ? "bg-rose-500/15 text-rose-200 border-rose-500/35"
                  : "bg-emerald-500/15 text-emerald-200 border-emerald-500/35"
              }`}
            >
              {marksMismatch ? (
                <>
                  <AlertTriangle className="w-4 h-4" /> Total Mismatch:{" "}
                  {computedMarks} / {totalMarks}
                </>
              ) : (
                <>
                  <CheckCircle2 className="w-4 h-4" /> Total Verified:{" "}
                  {computedMarks} / {totalMarks} Marks
                </>
              )}
            </div>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="lg:col-span-2">
              <label className="block text-[11px] text-slate-400 mb-1">
                Course
              </label>
              <select
                value={courseId || ""}
                onChange={(e) => setCourseId(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
              >
                {courses.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.course_code} — {c.course_name}
                  </option>
                ))}
              </select>
            </div>
            <div className="lg:col-span-2">
              <label className="block text-[11px] text-slate-400 mb-1">
                Blueprint Title
              </label>
              <input
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Total Marks
              </label>
              <input
                type="number"
                min={1}
                value={totalMarks}
                onChange={(e) => setTotalMarks(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white font-mono"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Exam Type
              </label>
              <input
                value={examType}
                onChange={(e) => setExamType(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Duration (Minutes)
              </label>
              <input
                type="number"
                min={15}
                value={durationMinutes}
                onChange={(e) => setDurationMinutes(Number(e.target.value))}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white font-mono"
              />
            </div>
          </div>

          {/* Sections */}
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-mono uppercase text-slate-400">
                Examination Sections
              </span>
              <button
                type="button"
                onClick={() =>
                  setSections([
                    ...sections,
                    {
                      name: `Part ${String.fromCharCode(65 + sections.length)}`,
                      question_count: 2,
                      marks_per_question: 5,
                      optional_questions: 0,
                      allowed_bloom_levels: ["Apply"],
                      co_distribution: {},
                      unit_distribution: {},
                      question_types: ["Descriptive"],
                      difficulty: null,
                    },
                  ])
                }
                className="text-xs text-cyan-300 hover:underline flex items-center gap-1 cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" /> Add Section
              </button>
            </div>

            {sections.map((sec, idx) => (
              <div
                key={idx}
                className="rounded-2xl bg-slate-950/60 border border-white/10 p-4 space-y-3"
              >
                <div className="grid grid-cols-12 gap-2.5 items-end">
                  <div className="col-span-4">
                    <label className="block text-[10px] text-slate-400 mb-1">
                      Section Name
                    </label>
                    <input
                      value={sec.name}
                      onChange={(e) =>
                        updateSection(idx, { name: e.target.value })
                      }
                      className="w-full px-3 py-1.5 rounded-lg bg-slate-900 border border-white/15 text-xs text-white"
                    />
                  </div>
                  <div className="col-span-3">
                    <label className="block text-[10px] text-slate-400 mb-1">
                      Questions
                    </label>
                    <input
                      type="number"
                      min={1}
                      value={sec.question_count}
                      onChange={(e) =>
                        updateSection(idx, {
                          question_count: Number(e.target.value),
                        })
                      }
                      className="w-full px-3 py-1.5 rounded-lg bg-slate-900 border border-white/15 text-xs text-white font-mono"
                    />
                  </div>
                  <div className="col-span-3">
                    <label className="block text-[10px] text-slate-400 mb-1">
                      Marks Each
                    </label>
                    <input
                      type="number"
                      min={1}
                      value={sec.marks_per_question}
                      onChange={(e) =>
                        updateSection(idx, {
                          marks_per_question: Number(e.target.value),
                        })
                      }
                      className="w-full px-3 py-1.5 rounded-lg bg-slate-900 border border-white/15 text-xs text-white font-mono"
                    />
                  </div>
                  <div className="col-span-2 flex items-center justify-between">
                    <span className="text-xs font-mono text-cyan-300">
                      ={sec.question_count * sec.marks_per_question}m
                    </span>
                    {sections.length > 1 && (
                      <button
                        type="button"
                        onClick={() =>
                          setSections(sections.filter((_, i) => i !== idx))
                        }
                        className="text-slate-500 hover:text-rose-400 p-1"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>

                <div className="flex flex-wrap gap-1.5 items-center">
                  <span className="text-[10px] font-mono text-slate-400 mr-1">
                    BLOOM:
                  </span>
                  {BLOOM_LEVELS.map((b) => {
                    const on = sec.allowed_bloom_levels.includes(b);
                    return (
                      <button
                        key={b}
                        type="button"
                        onClick={() => toggleBloom(idx, b)}
                        className={`px-2 py-0.5 rounded text-[11px] border cursor-pointer transition ${
                          on
                            ? "bg-violet-500/25 border-violet-400/50 text-violet-100"
                            : "bg-white/5 border-white/10 text-slate-400"
                        }`}
                      >
                        {b}
                      </button>
                    );
                  })}
                </div>

                <div className="flex flex-wrap gap-1.5 items-center">
                  <span className="text-[10px] font-mono text-slate-400 mr-1">
                    TYPES:
                  </span>
                  {QUESTION_TYPES.map((t) => {
                    const on = sec.question_types.includes(t);
                    return (
                      <button
                        key={t}
                        type="button"
                        onClick={() => toggleType(idx, t)}
                        className={`px-2 py-0.5 rounded text-[11px] border cursor-pointer transition ${
                          on
                            ? "bg-cyan-500/20 border-cyan-400/50 text-cyan-100"
                            : "bg-white/5 border-white/10 text-slate-400"
                        }`}
                      >
                        {t}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={marksMismatch}
              className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 text-white text-xs font-semibold shadow-lg shadow-violet-600/20 cursor-pointer disabled:opacity-40"
            >
              Save Verified Blueprint
            </button>
          </div>
        </form>

        {/* Saved Blueprints List */}
        <div className="lg:col-span-4 space-y-3">
          <div className="text-xs font-mono uppercase tracking-wider text-slate-400">
            Saved Course Blueprints ({blueprints.length})
          </div>
          {blueprints.map((bp) => (
            <div key={bp.id} className="ai-glass rounded-2xl p-4 space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-sm font-semibold text-white">
                    {bp.title}
                  </div>
                  <div className="text-xs text-slate-400">
                    {bp.exam_type} • {bp.total_marks} Marks •{" "}
                    {bp.duration_minutes}m
                  </div>
                </div>
                <button
                  onClick={() => handleDelete(bp.id)}
                  className="text-slate-500 hover:text-rose-400 p-1"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
              <div className="space-y-1 pt-2 border-t border-white/10">
                {bp.structure.sections.map((s, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-between text-xs text-slate-300"
                  >
                    <span>{s.name}</span>
                    <span className="font-mono text-cyan-300">
                      {s.question_count} × {s.marks_per_question} ={" "}
                      {s.question_count * s.marks_per_question}m
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
