"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  Download,
  Edit3,
  Eye,
  FileText,
  Lock,
  RefreshCw,
  Repeat,
  ShieldCheck,
  Wand2,
  X,
  XCircle,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { BloomBadge, StatusBadge } from "@/components/StatusBadge";
import {
  API_BASE,
  apiFetch,
  Course,
  PaperBlueprint,
  PaperQuestionItem,
  PaperTemplate,
  Question,
  QuestionPaper,
} from "@/lib/api";

export default function PaperDetailPage() {
  const params = useParams();
  const paperId = Number(params.id);

  const [paper, setPaper] = useState<QuestionPaper | null>(null);
  const [course, setCourse] = useState<Course | null>(null);
  const [blueprint, setBlueprint] = useState<PaperBlueprint | null>(null);
  const [template, setTemplate] = useState<PaperTemplate | null>(null);
  const [bankQuestions, setBankQuestions] = useState<Question[]>([]);

  const [editingPq, setEditingPq] = useState<PaperQuestionItem | null>(null);
  const [editText, setEditText] = useState("");
  const [replacePq, setReplacePq] = useState<PaperQuestionItem | null>(null);
  const [showPdfModal, setShowPdfModal] = useState(false);

  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");

  const loadPaper = async () => {
    const p = await apiFetch<QuestionPaper>(`/papers/${paperId}`);
    setPaper(p);
    const [c, bp, tpls, bank] = await Promise.all([
      apiFetch<Course>(`/courses/${p.course_id}`),
      apiFetch<PaperBlueprint>(`/blueprints/${p.blueprint_id}`),
      apiFetch<PaperTemplate[]>(`/templates`),
      apiFetch<Question[]>(`/questions?course_id=${p.course_id}&status_filter=Approved`),
    ]);
    setCourse(c);
    setBlueprint(bp);
    setTemplate(
      tpls.find((t) => t.id === p.template_id) ||
        tpls.find((t) => t.is_default) ||
        tpls[0] ||
        null
    );
    setBankQuestions(bank);
  };

  useEffect(() => {
    if (paperId) loadPaper().catch((e) => setError(e.message));
  }, [paperId]);

  const handleRevalidate = async () => {
    setBusy("validate");
    setError("");
    try {
      const updated = await apiFetch<QuestionPaper>(
        `/papers/${paperId}/validate`,
        { method: "POST" }
      );
      setPaper(updated);
      setBanner("Final paper validation telemetry refreshed.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Validation failed");
    } finally {
      setBusy("");
    }
  };

  const handleFinalize = async () => {
    setBusy("finalize");
    setError("");
    try {
      const updated = await apiFetch<QuestionPaper>(
        `/papers/${paperId}/finalize`,
        { method: "POST" }
      );
      setPaper(updated);
      setBanner(
        "Question Paper finalized! DOCX & PDF generated with SHA-256 verification."
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Finalization failed");
    } finally {
      setBusy("");
    }
  };

  const handleRegenSlot = async (pqId: number) => {
    setBusy(`regen-${pqId}`);
    setError("");
    try {
      const updated = await apiFetch<QuestionPaper>(
        `/papers/${paperId}/questions/${pqId}/regenerate`,
        { method: "POST" }
      );
      setPaper(updated);
      setBanner("Slot regenerated with AI and re-validated.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Regeneration failed");
    } finally {
      setBusy("");
    }
  };

  const handleInlineSave = async () => {
    if (!editingPq) return;
    setBusy("edit");
    try {
      const updated = await apiFetch<QuestionPaper>(
        `/papers/${paperId}/questions/${editingPq.id}`,
        {
          method: "PATCH",
          body: JSON.stringify({ question_text: editText }),
        }
      );
      setPaper(updated);
      setEditingPq(null);
      setBanner("Question updated and paper re-validated.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Edit failed");
    } finally {
      setBusy("");
    }
  };

  const handleReplace = async (newQid: number) => {
    if (!replacePq) return;
    setBusy("replace");
    try {
      const updated = await apiFetch<QuestionPaper>(
        `/papers/${paperId}/questions/${replacePq.id}/replace`,
        {
          method: "POST",
          body: JSON.stringify({ new_question_id: newQid }),
        }
      );
      setPaper(updated);
      setReplacePq(null);
      setBanner("Question replaced from approved bank.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Replace failed");
    } finally {
      setBusy("");
    }
  };

  const handleMove = async (pqId: number, direction: -1 | 1) => {
    if (!paper?.items) return;
    const ids = paper.items.map((x) => x.id);
    const idx = ids.indexOf(pqId);
    const target = idx + direction;
    if (target < 0 || target >= ids.length) return;
    // Keep within same section
    if (paper.items[idx].section_name !== paper.items[target].section_name) return;
    [ids[idx], ids[target]] = [ids[target], ids[idx]];
    const updated = await apiFetch<QuestionPaper>(
      `/papers/${paperId}/reorder`,
      {
        method: "POST",
        body: JSON.stringify({ ordered_paper_question_ids: ids }),
      }
    );
    setPaper(updated);
  };

  const summary = paper?.validation_summary;
  const items = paper?.items || [];
  const groupedSections: Record<string, PaperQuestionItem[]> = {};
  for (const item of items) {
    if (!groupedSections[item.section_name]) groupedSections[item.section_name] = [];
    groupedSections[item.section_name].push(item);
  }

  return (
    <AppShell
      title={paper?.title || `Question Paper #${paperId}`}
      subtitle="Paper Quality Dashboard, interactive university preview, and automated DOCX/PDF export"
      actions={
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={handleRevalidate}
            disabled={!!busy}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/15 text-xs text-slate-200 cursor-pointer"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 ${busy === "validate" ? "animate-spin" : ""}`}
            />
            Revalidate
          </button>
          <button
            onClick={() => setShowPdfModal(true)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-cyan-400/30 text-xs text-cyan-200 cursor-pointer"
          >
            <Eye className="w-3.5 h-3.5" /> Preview PDF
          </button>
          <a
            href={`${API_BASE}/papers/${paperId}/download/docx`}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/15 text-xs text-slate-200"
          >
            <Download className="w-3.5 h-3.5" /> DOCX
          </a>
          <a
            href={`${API_BASE}/papers/${paperId}/download/pdf`}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/15 text-xs text-slate-200"
          >
            <Download className="w-3.5 h-3.5" /> PDF
          </a>
          <button
            onClick={handleFinalize}
            disabled={!!busy}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 font-bold text-xs shadow-lg shadow-emerald-500/20 cursor-pointer disabled:opacity-50"
          >
            <Lock className="w-3.5 h-3.5" />
            {busy === "finalize" ? "Finalizing..." : "Finalize & Export"}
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
        <div className="mb-4 rounded-xl bg-emerald-500/15 border border-emerald-500/30 px-4 py-3 text-xs text-emerald-200 flex items-center justify-between">
          <span>{banner}</span>
          <button onClick={() => setBanner("")}>
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {paper && (
        <div className="grid lg:grid-cols-12 gap-6 items-start">
          {/* Left: Paper Quality Dashboard (Hint 14) */}
          <div className="lg:col-span-4 space-y-4 sticky top-24">
            <div className="ai-glass ai-glow-border rounded-2xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div className="text-xs font-mono uppercase text-cyan-300 flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4" /> Paper Quality Dashboard
                </div>
                <StatusBadge status={paper.status} />
              </div>

              <div
                className={`rounded-xl p-3 border text-xs font-mono flex items-center justify-between ${
                  summary?.ready
                    ? "bg-emerald-500/15 border-emerald-500/30 text-emerald-200"
                    : "bg-amber-500/15 border-amber-500/30 text-amber-200"
                }`}
              >
                <span>PAPER STATUS</span>
                <span className="font-bold">
                  {summary?.ready ? "READY FOR FINALIZATION" : "ISSUES FOUND"}
                </span>
              </div>

              {/* Deterministic Checks */}
              <div className="space-y-2 text-xs">
                {[
                  {
                    label: "Total Marks",
                    ok: summary?.total_marks?.valid,
                    val: `${summary?.total_marks?.actual ?? 0} / ${summary?.total_marks?.expected ?? 0}`,
                  },
                  {
                    label: "Question Count",
                    ok: summary?.question_count?.valid,
                    val: `${summary?.question_count?.actual ?? 0} / ${summary?.question_count?.expected ?? 0}`,
                  },
                  {
                    label: "Duplicate Check",
                    ok: summary?.duplicate_check?.valid,
                    val: summary?.duplicate_check?.valid
                      ? "No Duplicates"
                      : `${summary?.duplicate_check?.pairs?.length} Match(es)`,
                  },
                  {
                    label: "All Questions Approved",
                    ok: summary?.question_validation?.valid,
                    val: summary?.question_validation?.valid
                      ? "100% Approved"
                      : `${summary?.question_validation?.unapproved_ids?.length} Pending`,
                  },
                  {
                    label: "Blueprint Compliance",
                    ok: summary?.blueprint_compliance?.valid,
                    val: summary?.blueprint_compliance?.valid
                      ? "Compliant"
                      : "Mismatch",
                  },
                  {
                    label: "Syllabus Unit Coverage",
                    ok: summary?.syllabus_coverage?.valid,
                    val: `${summary?.syllabus_coverage?.covered_units ?? 0} / ${summary?.syllabus_coverage?.total_units ?? 0} Units`,
                  },
                ].map((chk) => (
                  <div
                    key={chk.label}
                    className="flex items-center justify-between py-1.5 border-b border-white/5"
                  >
                    <span className="flex items-center gap-2 text-slate-300">
                      {chk.ok ? (
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                      ) : (
                        <XCircle className="w-3.5 h-3.5 text-rose-400" />
                      )}
                      {chk.label}
                    </span>
                    <span className="font-mono text-slate-200">{chk.val}</span>
                  </div>
                ))}
              </div>

              {/* CO Distribution */}
              <div className="pt-2 space-y-2">
                <div className="text-[11px] font-mono uppercase text-slate-400">
                  CO Distribution
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries(summary?.co_distribution || {}).map(
                    ([co, cnt]) => (
                      <span
                        key={co}
                        className="px-2.5 py-1 rounded-lg bg-violet-500/15 border border-violet-400/30 text-xs font-mono text-violet-200"
                      >
                        {co}: {cnt}
                      </span>
                    )
                  )}
                </div>
              </div>

              {/* Bloom Distribution */}
              <div className="pt-1 space-y-2">
                <div className="text-[11px] font-mono uppercase text-slate-400">
                  Bloom Distribution
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries(summary?.bloom_distribution || {}).map(
                    ([bl, cnt]) => (
                      <span
                        key={bl}
                        className="px-2.5 py-1 rounded-lg bg-cyan-500/15 border border-cyan-400/30 text-xs font-mono text-cyan-200"
                      >
                        {bl}: {cnt}
                      </span>
                    )
                  )}
                </div>
              </div>

              {paper.document_hash && (
                <div className="pt-2 border-t border-white/10 text-[10px] font-mono text-slate-400 break-all">
                  <FileText className="w-3 h-3 inline mr-1 text-emerald-300" />
                  SHA-256: {paper.document_hash}
                </div>
              )}
            </div>
          </div>

          {/* Right: Interactive University Paper A4 Preview */}
          <div className="lg:col-span-8">
            <div className="bg-white text-slate-900 rounded-2xl shadow-2xl p-8 lg:p-10 border border-slate-200">
              {/* University Header */}
              <div className="text-center border-b-2 border-slate-800 pb-4 mb-5">
                <div className="text-xl font-extrabold tracking-wide uppercase text-slate-900">
                  {template?.university_name ||
                    "SYNAPSE INSTITUTE OF TECHNOLOGY"}
                </div>
                {template?.university_subtitle && (
                  <div className="text-xs text-slate-600 mt-0.5">
                    {template.university_subtitle}
                  </div>
                )}
                <div className="text-sm font-bold uppercase mt-2 text-slate-800">
                  {blueprint?.exam_type || "END SEMESTER EXAMINATION"} —{" "}
                  {paper.academic_year}
                </div>
              </div>

              {/* Metadata Box */}
              <div className="grid grid-cols-2 border border-slate-400 text-xs mb-5 bg-slate-50">
                <div className="p-2.5 border-b border-r border-slate-300 font-semibold">
                  Course Code: {course?.course_code}
                </div>
                <div className="p-2.5 border-b border-slate-300 font-semibold">
                  Programme: {course?.programme}
                </div>
                <div className="p-2.5 border-b border-r border-slate-300 font-semibold">
                  Course Name: {course?.course_name}
                </div>
                <div className="p-2.5 border-b border-slate-300 font-semibold">
                  Semester: {course?.semester}
                </div>
                <div className="p-2.5 border-r border-slate-300 font-semibold">
                  Duration: {blueprint?.duration_minutes ?? 180} Minutes
                </div>
                <div className="p-2.5 font-semibold">
                  Maximum Marks: {blueprint?.total_marks ?? 70}
                </div>
              </div>

              {/* Instructions */}
              <div className="mb-6 text-xs text-slate-700">
                <div className="font-bold text-slate-900 mb-1">
                  Instructions:
                </div>
                <ol className="list-decimal list-inside space-y-0.5">
                  {(
                    template?.instructions || [
                      "All sections are compulsory.",
                      "Figures to the right indicate full marks.",
                    ]
                  ).map((inst, i) => (
                    <li key={i}>{inst}</li>
                  ))}
                </ol>
              </div>

              {/* Sections & Questions */}
              <div className="space-y-6">
                {Object.entries(groupedSections).map(([secName, secItems]) => (
                  <div key={secName} className="space-y-3">
                    <div className="flex items-center justify-between bg-slate-100 border-y border-slate-300 px-3 py-1.5">
                      <span className="text-xs font-extrabold uppercase tracking-wider text-slate-900">
                        {secName}
                      </span>
                      <span className="text-xs font-bold text-slate-700">
                        ({secItems.length} × {secItems[0]?.marks} ={" "}
                        {secItems.reduce((a, b) => a + b.marks, 0)} Marks)
                      </span>
                    </div>

                    <div className="divide-y divide-slate-200">
                      {secItems.map((pq) => (
                        <div key={pq.id} className="py-3 group">
                          <div className="flex items-start justify-between gap-4">
                            <div className="text-sm text-slate-900 leading-relaxed flex-1">
                              <span className="font-bold mr-1.5">
                                Q{pq.question_order}.
                              </span>
                              {pq.question.question_text}
                            </div>
                            <div className="font-bold text-sm text-slate-900 shrink-0">
                              [{pq.marks}]
                            </div>
                          </div>

                          {/* Faculty Metadata & Controls Strip */}
                          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 bg-slate-900 text-slate-100 rounded-xl px-3 py-1.5 text-[11px]">
                            <div className="flex items-center gap-2">
                              <BloomBadge level={pq.question.bloom_level} />
                              <span className="font-mono text-cyan-300">
                                {pq.question.difficulty}
                              </span>
                              <span className="text-slate-400">
                                • {pq.question.topic}
                              </span>
                            </div>

                            <div className="flex items-center gap-1">
                              <button
                                onClick={() => handleMove(pq.id, -1)}
                                title="Move Up"
                                className="p-1 hover:bg-white/10 rounded cursor-pointer"
                              >
                                <ArrowUp className="w-3.5 h-3.5" />
                              </button>
                              <button
                                onClick={() => handleMove(pq.id, 1)}
                                title="Move Down"
                                className="p-1 hover:bg-white/10 rounded cursor-pointer"
                              >
                                <ArrowDown className="w-3.5 h-3.5" />
                              </button>
                              <button
                                onClick={() => {
                                  setEditingPq(pq);
                                  setEditText(pq.question.question_text);
                                }}
                                className="px-2 py-0.5 rounded bg-white/10 hover:bg-white/20 flex items-center gap-1 cursor-pointer"
                              >
                                <Edit3 className="w-3 h-3" /> Edit
                              </button>
                              <button
                                onClick={() => setReplacePq(pq)}
                                className="px-2 py-0.5 rounded bg-white/10 hover:bg-white/20 flex items-center gap-1 cursor-pointer"
                              >
                                <Repeat className="w-3 h-3" /> Replace
                              </button>
                              <button
                                disabled={busy === `regen-${pq.id}`}
                                onClick={() => handleRegenSlot(pq.id)}
                                className="px-2 py-0.5 rounded bg-violet-600/60 hover:bg-violet-500 flex items-center gap-1 cursor-pointer"
                              >
                                <Wand2 className="w-3 h-3" />{" "}
                                {busy === `regen-${pq.id}`
                                  ? "..."
                                  : "AI Regen"}
                              </button>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Inline Edit Modal */}
      {editingPq && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="ai-glass ai-glow-border rounded-2xl w-full max-w-lg p-6 space-y-4">
            <h3 className="text-base font-bold text-white">
              Edit Q{editingPq.question_order} Inline
            </h3>
            <textarea
              rows={4}
              value={editText}
              onChange={(e) => setEditText(e.target.value)}
              className="w-full p-3 rounded-xl bg-slate-950 border border-white/15 text-sm text-white"
            />
            <div className="flex justify-end gap-2">
              <button
                onClick={() => setEditingPq(null)}
                className="px-4 py-2 rounded-xl bg-white/5 text-xs text-slate-300"
              >
                Cancel
              </button>
              <button
                onClick={handleInlineSave}
                className="px-4 py-2 rounded-xl bg-cyan-500 text-slate-950 font-semibold text-xs cursor-pointer"
              >
                Save &amp; Revalidate Paper
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Replace Question Modal */}
      {replacePq && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="ai-glass ai-glow-border rounded-2xl w-full max-w-2xl p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-white">
                Replace Q{replacePq.question_order} ({replacePq.marks} Marks)
                from Approved Bank
              </h3>
              <button onClick={() => setReplacePq(null)}>
                <X className="w-5 h-5 text-slate-400" />
              </button>
            </div>
            <div className="space-y-2 max-h-96 overflow-y-auto">
              {bankQuestions
                .filter(
                  (bq) =>
                    bq.marks === replacePq.marks &&
                    bq.id !== replacePq.question_id
                )
                .map((bq) => (
                  <div
                    key={bq.id}
                    className="rounded-xl bg-white/[0.03] border border-white/10 p-3 flex items-center justify-between gap-3"
                  >
                    <div>
                      <div className="text-xs text-white">
                        {bq.question_text}
                      </div>
                      <div className="flex items-center gap-2 mt-1.5 text-[10px]">
                        <BloomBadge level={bq.bloom_level} />
                        <span className="text-slate-400">{bq.topic}</span>
                      </div>
                    </div>
                    <button
                      onClick={() => handleReplace(bq.id)}
                      className="px-3 py-1.5 rounded-lg bg-cyan-500 text-slate-950 text-xs font-semibold shrink-0 cursor-pointer"
                    >
                      Select
                    </button>
                  </div>
                ))}
            </div>
          </div>
        </div>
      )}

      {/* Inline PDF Viewer Modal */}
      {showPdfModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="ai-glass rounded-2xl w-full max-w-5xl h-[88vh] flex flex-col overflow-hidden">
            <div className="flex items-center justify-between px-5 py-3 border-b border-white/10">
              <span className="text-sm font-semibold text-white">
                Generated University Question Paper — PDF Output
              </span>
              <button
                onClick={() => setShowPdfModal(false)}
                className="p-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-slate-300"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <iframe
              src={`${API_BASE}/papers/${paperId}/download/pdf?inline=true`}
              className="w-full flex-1 bg-white"
              title="PDF Preview"
            />
          </div>
        </div>
      )}
    </AppShell>
  );
}
