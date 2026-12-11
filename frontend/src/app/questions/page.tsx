"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  BrainCircuit,
  Check,
  CheckCircle2,
  CopyCheck,
  Edit3,
  History,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Trash2,
  Wand2,
  X,
  XCircle,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { BloomBadge, StatusBadge } from "@/components/StatusBadge";
import {
  apiFetch,
  BloomLevel,
  Course,
  CourseOutcome,
  Difficulty,
  Question,
  QuestionType,
  QuestionVersion,
  Unit,
  ValidationReport,
} from "@/lib/api";

interface RegenCandidate {
  question_text: string;
  bloom_level: BloomLevel;
  marks: number;
  validation: ValidationReport;
}

interface DuplicateMatch {
  kind: string;
  score: number;
  question_a: { id: number; text: string; status: string };
  question_b: { id: number; text: string; status: string };
}

const BLOOM_LEVELS: BloomLevel[] = [
  "Remember",
  "Understand",
  "Apply",
  "Analyze",
  "Evaluate",
  "Create",
];

export default function QuestionsPage() {
  const [courses, setCourses] = useState<Course[]>([]);
  const [courseId, setCourseId] = useState<number | null>(null);
  const [outcomes, setOutcomes] = useState<CourseOutcome[]>([]);
  const [units, setUnits] = useState<Unit[]>([]);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [selected, setSelected] = useState<Question | null>(null);

  // Filters
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [bloomFilter, setBloomFilter] = useState("");

  // Modals & drawers
  const [showCreate, setShowCreate] = useState(false);
  const [showVersions, setShowVersions] = useState(false);
  const [versions, setVersions] = useState<QuestionVersion[]>([]);
  const [showDupScan, setShowDupScan] = useState(false);
  const [dupMatches, setDupMatches] = useState<DuplicateMatch[]>([]);

  // AI states
  const [validating, setValidating] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [alternatives, setAlternatives] = useState<RegenCandidate[]>([]);
  const [editingText, setEditingText] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");

  // Create form
  const [form, setForm] = useState({
    unit_id: 0,
    co_id: 0,
    topic: "",
    question_text: "",
    marks: 5,
    question_type: "Descriptive" as QuestionType,
    bloom_level: "Understand" as BloomLevel,
    difficulty: "Medium" as Difficulty,
    keywords_raw: "",
    question_group_id: "",
  });

  useEffect(() => {
    apiFetch<Course[]>("/courses").then((list) => {
      setCourses(list);
      if (list.length > 0) setCourseId(list[0].id);
    });
  }, []);

  const loadCourseContextAndQuestions = async (cid: number) => {
    const [coList, unitList, qList] = await Promise.all([
      apiFetch<CourseOutcome[]>(`/courses/${cid}/outcomes`),
      apiFetch<Unit[]>(`/courses/${cid}/units`),
      apiFetch<Question[]>(`/questions?course_id=${cid}`),
    ]);
    setOutcomes(coList);
    setUnits(unitList);
    setQuestions(qList);
    setForm((prev) => ({
      ...prev,
      unit_id: unitList[0]?.id || 0,
      co_id: coList[0]?.id || 0,
      topic: unitList[0]?.topics?.[0] || "",
    }));
    if (selected) {
      const updated = qList.find((x) => x.id === selected.id);
      setSelected(updated || qList[0] || null);
    } else if (qList.length > 0) {
      setSelected(qList[0]);
    }
  };

  useEffect(() => {
    if (courseId) {
      loadCourseContextAndQuestions(courseId).catch((e) =>
        setError(e.message)
      );
    }
  }, [courseId]);

  const filteredQuestions = questions.filter((q) => {
    if (statusFilter && q.status !== statusFilter) return false;
    if (bloomFilter && q.bloom_level !== bloomFilter) return false;
    if (
      search &&
      !q.question_text.toLowerCase().includes(search.toLowerCase()) &&
      !q.topic.toLowerCase().includes(search.toLowerCase())
    )
      return false;
    return true;
  });

  const handleCreateQuestion = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!courseId) return;
    setError("");
    try {
      const created = await apiFetch<Question>("/questions", {
        method: "POST",
        body: JSON.stringify({
          course_id: courseId,
          unit_id: Number(form.unit_id),
          co_id: Number(form.co_id),
          topic: form.topic,
          question_text: form.question_text,
          marks: Number(form.marks),
          question_type: form.question_type,
          bloom_level: form.bloom_level,
          difficulty: form.difficulty,
          keywords: form.keywords_raw
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean),
          question_group_id: form.question_group_id || null,
        }),
      });
      setShowCreate(false);
      setForm({ ...form, question_text: "", question_group_id: "" });
      await loadCourseContextAndQuestions(courseId);
      setSelected(created);
      setBanner("Question added to bank. Run AI Validation to inspect quality.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create question");
    }
  };

  const handleValidate = async (qid: number) => {
    setValidating(true);
    setError("");
    setAlternatives([]);
    try {
      await apiFetch(`/validation/question/${qid}`, { method: "POST" });
      if (courseId) await loadCourseContextAndQuestions(courseId);
      setBanner("AI multi-check validation complete.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Validation failed");
    } finally {
      setValidating(false);
    }
  };

  const handleRegenerate = async (qid: number) => {
    setRegenerating(true);
    setError("");
    try {
      const res = await apiFetch<{ candidates: RegenCandidate[] }>(
        `/validation/regenerate/${qid}`,
        {
          method: "POST",
          body: JSON.stringify({ count: 3 }),
        }
      );
      setAlternatives(res.candidates);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Regeneration failed");
    } finally {
      setRegenerating(false);
    }
  };

  const handleAcceptRewrite = async (
    qid: number,
    text: string,
    bloom?: BloomLevel
  ) => {
    setError("");
    try {
      const updated = await apiFetch<Question>(
        `/validation/accept-correction/${qid}`,
        {
          method: "POST",
          body: JSON.stringify({
            question_text: text,
            bloom_level: bloom || null,
            change_reason: "AI_Suggested",
          }),
        }
      );
      setAlternatives([]);
      if (courseId) await loadCourseContextAndQuestions(courseId);
      setSelected(updated);
      setBanner(
        `Updated to v${updated.version} and re-validated via AI pipeline.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed");
    }
  };

  const handleManualSave = async () => {
    if (!selected || editingText === null) return;
    try {
      const updated = await apiFetch<Question>(`/questions/${selected.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          question_text: editingText,
          change_reason: "Faculty_Edited",
        }),
      });
      setEditingText(null);
      if (courseId) await loadCourseContextAndQuestions(courseId);
      setSelected(updated);
      await handleValidate(updated.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    }
  };

  const handleApprove = async (qid: number) => {
    const updated = await apiFetch<Question>(`/questions/${qid}/approve`, {
      method: "POST",
    });
    if (courseId) await loadCourseContextAndQuestions(courseId);
    setSelected(updated);
    setBanner(`Question #${qid} approved for examination paper generation.`);
  };

  const handleReject = async (qid: number) => {
    const updated = await apiFetch<Question>(`/questions/${qid}/reject`, {
      method: "POST",
    });
    if (courseId) await loadCourseContextAndQuestions(courseId);
    setSelected(updated);
  };

  const handleDelete = async (qid: number) => {
    await apiFetch(`/questions/${qid}`, { method: "DELETE" });
    setSelected(null);
    if (courseId) await loadCourseContextAndQuestions(courseId);
  };

  const openVersions = async (qid: number) => {
    const list = await apiFetch<QuestionVersion[]>(`/questions/${qid}/versions`);
    setVersions(list);
    setShowVersions(true);
  };

  const runDuplicateScan = async () => {
    if (!courseId) return;
    const res = await apiFetch<{ matches: DuplicateMatch[] }>(
      `/validation/duplicates/scan/${courseId}`
    );
    setDupMatches(res.matches);
    setShowDupScan(true);
  };

  const coMap = Object.fromEntries(outcomes.map((c) => [c.id, c]));
  const unitMap = Object.fromEntries(units.map((u) => [u.id, u]));

  return (
    <AppShell
      title="Question Bank & AI Validator"
      subtitle="Multi-check NLP validation, Bloom cognitive verification, semantic duplicate detection & AI regeneration"
      actions={
        <div className="flex items-center gap-2">
          <button
            onClick={runDuplicateScan}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-cyan-400/30 text-cyan-200 text-xs font-semibold cursor-pointer"
          >
            <CopyCheck className="w-4 h-4" /> Scan Duplicates
          </button>
          <button
            onClick={() => setShowCreate(true)}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 text-white text-xs font-semibold shadow-lg shadow-violet-600/25 cursor-pointer"
          >
            <Plus className="w-4 h-4" /> Add Question
          </button>
        </div>
      }
    >
      {error && (
        <div className="mb-4 rounded-xl bg-rose-500/15 border border-rose-500/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}
      {banner && (
        <div className="mb-4 rounded-xl bg-cyan-500/15 border border-cyan-400/30 px-4 py-2.5 text-xs text-cyan-200 flex items-center justify-between">
          <span>{banner}</span>
          <button onClick={() => setBanner("")}>
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Filter Bar */}
      <div className="ai-glass rounded-2xl p-4 mb-6 grid sm:grid-cols-2 lg:grid-cols-12 gap-3">
        <select
          value={courseId || ""}
          onChange={(e) => setCourseId(Number(e.target.value))}
          className="lg:col-span-3 px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-xs text-white"
        >
          {courses.map((c) => (
            <option key={c.id} value={c.id}>
              {c.course_code} — {c.course_name}
            </option>
          ))}
        </select>

        <div className="lg:col-span-5 relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search question text or topic..."
            className="w-full pl-9 pr-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-xs text-white"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="lg:col-span-2 px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-xs text-white"
        >
          <option value="">All Statuses</option>
          {[
            "Approved",
            "Invalid",
            "Draft",
            "Under_Validation",
            "AI_Corrected",
            "Rejected",
          ].map((s) => (
            <option key={s} value={s}>
              {s.replace(/_/g, " ")}
            </option>
          ))}
        </select>

        <select
          value={bloomFilter}
          onChange={(e) => setBloomFilter(e.target.value)}
          className="lg:col-span-2 px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-xs text-white"
        >
          <option value="">All Bloom Levels</option>
          {BLOOM_LEVELS.map((b) => (
            <option key={b} value={b}>
              {b}
            </option>
          ))}
        </select>
      </div>

      {/* Split Pane: List + AI Validation Inspector */}
      <div className="grid lg:grid-cols-12 gap-6 items-start">
        {/* Question List */}
        <div className="lg:col-span-6 space-y-3 max-h-[75vh] overflow-y-auto pr-1">
          {filteredQuestions.map((q) => {
            const isSel = selected?.id === q.id;
            const co = coMap[q.co_id];
            const unit = unitMap[q.unit_id];
            return (
              <div
                key={q.id}
                onClick={() => {
                  setSelected(q);
                  setAlternatives([]);
                  setEditingText(null);
                }}
                className={`rounded-2xl p-4 cursor-pointer transition-all ${
                  isSel
                    ? "ai-glass ai-glow-border"
                    : "ai-glass hover:border-white/25"
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[11px] text-slate-400">
                      #{q.id} • v{q.version}
                    </span>
                    <StatusBadge status={q.status} />
                    {q.question_group_id && (
                      <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-200 border border-indigo-400/30">
                        {q.question_group_id}
                      </span>
                    )}
                  </div>
                  <span className="font-mono text-xs font-bold text-cyan-300">
                    {q.marks} Marks
                  </span>
                </div>

                <p className="text-sm text-slate-100 leading-relaxed">
                  {q.question_text}
                </p>

                <div className="flex flex-wrap items-center gap-2 mt-3 text-[11px]">
                  <BloomBadge level={q.bloom_level} />
                  <span className="px-2 py-0.5 rounded bg-white/5 text-slate-300 border border-white/10">
                    {co?.co_code || "CO"}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-white/5 text-slate-300 border border-white/10">
                    Unit {unit?.unit_number || "?"}
                  </span>
                  <span className="px-2 py-0.5 rounded bg-white/5 text-slate-400">
                    {q.difficulty} • {q.question_type}
                  </span>
                </div>
              </div>
            );
          })}
          {filteredQuestions.length === 0 && (
            <div className="ai-glass rounded-2xl p-8 text-center text-sm text-slate-400">
              No questions match your current filter.
            </div>
          )}
        </div>

        {/* AI Validation & Regeneration Inspector */}
        <div className="lg:col-span-6 sticky top-24">
          {selected ? (
            <div className="ai-glass ai-glow-border rounded-2xl p-6 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 text-xs font-mono text-cyan-300">
                    <BrainCircuit className="w-4 h-4" /> AI VALIDATION
                    INSPECTOR • Q#{selected.id}
                  </div>
                  <div className="flex items-center gap-2 mt-1.5">
                    <StatusBadge status={selected.status} />
                    <BloomBadge level={selected.bloom_level} />
                    <span className="text-xs font-mono text-slate-400">
                      Source: {selected.source}
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => openVersions(selected.id)}
                    className="p-2 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 text-xs flex items-center gap-1 cursor-pointer"
                    title="Version History"
                  >
                    <History className="w-3.5 h-3.5" /> v{selected.version}
                  </button>
                  <button
                    onClick={() =>
                      setEditingText(
                        editingText === null ? selected.question_text : null
                      )
                    }
                    className="p-2 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300 cursor-pointer"
                    title="Edit Question"
                  >
                    <Edit3 className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => handleDelete(selected.id)}
                    className="p-2 rounded-lg bg-white/5 hover:bg-rose-500/20 text-slate-400 hover:text-rose-300 cursor-pointer"
                    title="Delete Question"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>

              {/* Question Text or Inline Editor */}
              {editingText !== null ? (
                <div className="space-y-2">
                  <textarea
                    rows={3}
                    value={editingText}
                    onChange={(e) => setEditingText(e.target.value)}
                    className="w-full p-3 rounded-xl bg-slate-950 border border-cyan-400/40 text-sm text-white"
                  />
                  <div className="flex justify-end gap-2">
                    <button
                      onClick={() => setEditingText(null)}
                      className="px-3 py-1.5 rounded-lg bg-white/5 text-xs text-slate-300"
                    >
                      Cancel
                    </button>
                    <button
                      onClick={handleManualSave}
                      className="px-3 py-1.5 rounded-lg bg-cyan-500 text-slate-950 font-semibold text-xs cursor-pointer"
                    >
                      Save &amp; Revalidate
                    </button>
                  </div>
                </div>
              ) : (
                <div className="rounded-xl bg-slate-950/60 border border-white/10 p-4 text-sm text-white leading-relaxed">
                  {selected.question_text}
                </div>
              )}

              {/* Action Buttons */}
              <div className="flex flex-wrap gap-2">
                <button
                  disabled={validating}
                  onClick={() => handleValidate(selected.id)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 text-white text-xs font-semibold hover:brightness-110 cursor-pointer disabled:opacity-50"
                >
                  <RefreshCw
                    className={`w-3.5 h-3.5 ${validating ? "animate-spin" : ""}`}
                  />
                  {validating ? "Analyzing..." : "Run AI Validation"}
                </button>

                <button
                  disabled={regenerating}
                  onClick={() => handleRegenerate(selected.id)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-cyan-500/20 hover:bg-cyan-500/30 border border-cyan-400/30 text-cyan-200 text-xs font-semibold cursor-pointer disabled:opacity-50"
                >
                  <Wand2 className="w-3.5 h-3.5" />
                  {regenerating
                    ? "Generating..."
                    : "Regenerate 3 Alternatives"}
                </button>

                <button
                  onClick={() => handleApprove(selected.id)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-500/20 hover:bg-emerald-500/30 border border-emerald-400/30 text-emerald-200 text-xs font-semibold cursor-pointer"
                >
                  <ThumbsUp className="w-3.5 h-3.5" /> Approve
                </button>

                <button
                  onClick={() => handleReject(selected.id)}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-rose-500/15 hover:bg-rose-500/25 border border-rose-400/25 text-rose-200 text-xs font-semibold cursor-pointer"
                >
                  <ThumbsDown className="w-3.5 h-3.5" /> Reject
                </button>
              </div>

              {/* Validation Report Display */}
              {selected.validation_report ? (
                <div className="space-y-4 pt-2 border-t border-white/10">
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 text-xs font-mono">
                      {selected.validation_report.valid ? (
                        <span className="text-emerald-300 flex items-center gap-1.5 font-semibold">
                          <CheckCircle2 className="w-4 h-4" /> VALIDATION PASSED
                        </span>
                      ) : (
                        <span className="text-rose-300 flex items-center gap-1.5 font-semibold">
                          <AlertTriangle className="w-4 h-4" /> VALIDATION
                          ISSUES DETECTED
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] font-mono text-slate-400">
                      Detected Bloom:{" "}
                      <span className="text-cyan-300 font-semibold">
                        {selected.validation_report.detected_bloom}
                      </span>{" "}
                      ({Math.round((selected.validation_report.confidence || 0.9) * 100)}
                      %)
                    </div>
                  </div>

                  {/* 9-Check Matrix */}
                  {selected.validation_report.checks && (
                    <div className="grid grid-cols-3 gap-2">
                      {Object.entries(selected.validation_report.checks).map(
                        ([key, ok]) => (
                          <div
                            key={key}
                            className={`flex items-center justify-between px-2.5 py-1.5 rounded-lg text-[11px] border ${
                              ok
                                ? "bg-emerald-500/10 border-emerald-500/25 text-emerald-200"
                                : "bg-rose-500/15 border-rose-500/35 text-rose-200"
                            }`}
                          >
                            <span className="capitalize truncate">
                              {key.replace(/_/g, " ")}
                            </span>
                            {ok ? (
                              <Check className="w-3.5 h-3.5 shrink-0" />
                            ) : (
                              <XCircle className="w-3.5 h-3.5 shrink-0" />
                            )}
                          </div>
                        )
                      )}
                    </div>
                  )}

                  {/* Issues */}
                  {selected.validation_report.issues.length > 0 && (
                    <div className="rounded-xl bg-rose-500/10 border border-rose-500/25 p-3 space-y-1">
                      <div className="text-[11px] font-mono uppercase text-rose-300 font-semibold">
                        Explainable Issues
                      </div>
                      <ul className="list-disc list-inside text-xs text-rose-100 space-y-1">
                        {selected.validation_report.issues.map((iss, i) => (
                          <li key={i}>{iss}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Recommendation & Suggested Rewrite */}
                  <div className="rounded-xl bg-violet-500/10 border border-violet-400/25 p-3.5 space-y-2">
                    <div className="text-[11px] font-mono uppercase text-violet-200 flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5 text-cyan-300" /> AI
                      Recommendation
                    </div>
                    <p className="text-xs text-slate-200">
                      {selected.validation_report.recommendation}
                    </p>
                    {selected.validation_report.suggested_rewrite && (
                      <div className="pt-2 border-t border-white/10 space-y-2">
                        <div className="text-[11px] font-mono text-cyan-300">
                          SUGGESTED CORRECTION:
                        </div>
                        <div className="text-xs text-white bg-slate-950/60 rounded-lg p-2.5 border border-white/10">
                          {selected.validation_report.suggested_rewrite}
                        </div>
                        <button
                          onClick={() =>
                            handleAcceptRewrite(
                              selected.id,
                              selected.validation_report!.suggested_rewrite!
                            )
                          }
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-500 text-slate-950 font-semibold text-xs cursor-pointer"
                        >
                          <ShieldCheck className="w-3.5 h-3.5" /> Accept AI
                          Correction &amp; Revalidate
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <div className="text-xs text-slate-400 border-t border-white/10 pt-3">
                  Not yet validated by AI engine. Click &ldquo;Run AI
                  Validation&rdquo; above.
                </div>
              )}

              {/* Generated Alternatives */}
              {alternatives.length > 0 && (
                <div className="space-y-2.5 pt-2 border-t border-white/10">
                  <div className="text-xs font-mono uppercase text-cyan-300">
                    AI-Regenerated Validated Alternatives
                  </div>
                  {alternatives.map((alt, i) => (
                    <div
                      key={i}
                      className="rounded-xl bg-slate-950/80 border border-cyan-500/25 p-3 space-y-2"
                    >
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="font-mono text-slate-400">
                          Candidate #{i + 1} • {alt.bloom_level}
                        </span>
                        <span
                          className={`font-mono px-2 py-0.5 rounded ${
                            alt.validation.valid
                              ? "bg-emerald-500/20 text-emerald-300"
                              : "bg-amber-500/20 text-amber-300"
                          }`}
                        >
                          {alt.validation.valid
                            ? "Pre-Validated OK"
                            : "Needs Review"}
                        </span>
                      </div>
                      <p className="text-xs text-white">{alt.question_text}</p>
                      <button
                        onClick={() =>
                          handleAcceptRewrite(
                            selected.id,
                            alt.question_text,
                            alt.bloom_level
                          )
                        }
                        className="px-3 py-1 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-[11px] font-semibold cursor-pointer"
                      >
                        Adopt This Alternative
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="ai-glass rounded-2xl p-10 text-center text-sm text-slate-400">
              Select a question from the list to inspect AI validation and
              regeneration controls.
            </div>
          )}
        </div>
      </div>

      {/* Add Question Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="ai-glass ai-glow-border rounded-2xl w-full max-w-2xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-bold text-white">
                Add New Question to Bank
              </h3>
              <button onClick={() => setShowCreate(false)}>
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>
            <form onSubmit={handleCreateQuestion} className="space-y-3">
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Unit
                  </label>
                  <select
                    value={form.unit_id}
                    onChange={(e) => {
                      const uid = Number(e.target.value);
                      const u = units.find((x) => x.id === uid);
                      setForm({
                        ...form,
                        unit_id: uid,
                        topic: u?.topics?.[0] || "",
                      });
                    }}
                    className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                  >
                    {units.map((u) => (
                      <option key={u.id} value={u.id}>
                        Unit {u.unit_number}: {u.unit_title}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Course Outcome
                  </label>
                  <select
                    value={form.co_id}
                    onChange={(e) =>
                      setForm({ ...form, co_id: Number(e.target.value) })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                  >
                    {outcomes.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.co_code}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Topic
                  </label>
                  <input
                    value={form.topic}
                    onChange={(e) => setForm({ ...form, topic: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Question Text
                </label>
                <textarea
                  required
                  rows={3}
                  value={form.question_text}
                  onChange={(e) =>
                    setForm({ ...form, question_text: e.target.value })
                  }
                  placeholder="Enter academic question text..."
                  className="w-full p-3 rounded-xl bg-slate-950 border border-white/15 text-sm text-white"
                />
              </div>

              <div className="grid grid-cols-4 gap-3">
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Marks
                  </label>
                  <input
                    type="number"
                    min={1}
                    value={form.marks}
                    onChange={(e) =>
                      setForm({ ...form, marks: Number(e.target.value) })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                  />
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Type
                  </label>
                  <select
                    value={form.question_type}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        question_type: e.target.value as QuestionType,
                      })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                  >
                    {["Short", "Descriptive", "Numerical", "MCQ"].map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Bloom Level
                  </label>
                  <select
                    value={form.bloom_level}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        bloom_level: e.target.value as BloomLevel,
                      })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                  >
                    {BLOOM_LEVELS.map((b) => (
                      <option key={b} value={b}>
                        {b}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    Difficulty
                  </label>
                  <select
                    value={form.difficulty}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        difficulty: e.target.value as Difficulty,
                      })
                    }
                    className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                  >
                    {["Easy", "Medium", "Hard"].map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <input
                  placeholder="Keywords (comma-separated)"
                  value={form.keywords_raw}
                  onChange={(e) =>
                    setForm({ ...form, keywords_raw: e.target.value })
                  }
                  className="px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                />
                <input
                  placeholder="Variant Group ID (optional e.g. QG-1023)"
                  value={form.question_group_id}
                  onChange={(e) =>
                    setForm({ ...form, question_group_id: e.target.value })
                  }
                  className="px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="px-4 py-2 rounded-xl bg-white/5 text-xs text-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 text-white text-xs font-semibold cursor-pointer"
                >
                  Save Question
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Version History Modal */}
      {showVersions && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="ai-glass ai-glow-border rounded-2xl w-full max-w-xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-white">
                Question Version History
              </h3>
              <button onClick={() => setShowVersions(false)}>
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>
            <div className="space-y-2.5 max-h-96 overflow-y-auto">
              {versions.map((v) => (
                <div
                  key={v.id}
                  className="rounded-xl bg-white/[0.03] border border-white/10 p-3.5"
                >
                  <div className="flex items-center justify-between text-xs font-mono mb-1.5">
                    <span className="text-cyan-300">
                      Version {v.version_number} — {v.change_reason}
                    </span>
                    <span className="text-slate-400">
                      {new Date(v.created_at).toLocaleString()}
                    </span>
                  </div>
                  <p className="text-xs text-slate-200">{v.question_text}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Duplicate Scanner Modal */}
      {showDupScan && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="ai-glass ai-glow-border rounded-2xl w-full max-w-2xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <CopyCheck className="w-4 h-4 text-cyan-300" /> Exact &amp;
                Semantic Duplicate Scan Results
              </h3>
              <button onClick={() => setShowDupScan(false)}>
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>
            {dupMatches.length === 0 ? (
              <div className="p-6 text-center text-sm text-emerald-300">
                No exact or semantic duplicates detected above threshold.
              </div>
            ) : (
              <div className="space-y-3 max-h-96 overflow-y-auto">
                {dupMatches.map((m, idx) => (
                  <div
                    key={idx}
                    className="rounded-xl bg-amber-500/10 border border-amber-400/30 p-4 space-y-2"
                  >
                    <div className="flex items-center justify-between text-xs font-mono">
                      <span className="uppercase text-amber-300 font-bold">
                        {m.kind} Duplicate
                      </span>
                      <span className="text-cyan-300">
                        Similarity: {Math.round(m.score * 100)}%
                      </span>
                    </div>
                    <div className="text-xs text-slate-200">
                      <span className="font-mono text-slate-400">
                        Q#{m.question_a.id}:
                      </span>{" "}
                      {m.question_a.text}
                    </div>
                    <div className="text-xs text-slate-200">
                      <span className="font-mono text-slate-400">
                        Q#{m.question_b.id}:
                      </span>{" "}
                      {m.question_b.text}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </AppShell>
  );
}
