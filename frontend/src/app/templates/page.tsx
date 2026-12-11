"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  FileText,
  Image as ImageIcon,
  Plus,
  Trash2,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { API_BASE, apiFetch, getStoredToken, PaperTemplate } from "@/lib/api";

export default function TemplatesPage() {
  const [templates, setTemplates] = useState<PaperTemplate[]>([]);
  const [selected, setSelected] = useState<PaperTemplate | null>(null);
  const [banner, setBanner] = useState("");
  const [error, setError] = useState("");

  const [form, setForm] = useState({
    name: "",
    university_name: "SYNAPSE INSTITUTE OF TECHNOLOGY",
    university_subtitle: "Autonomous University Examination Cell",
    exam_name: "END SEMESTER EXAMINATION",
    header_text: "Academic Year 2026-27",
    footer_text: "Confidential — University Examination Cell",
    instructions_raw:
      "All sections are compulsory.\nFigures to the right indicate full marks.\nAssume suitable data wherever necessary.",
    show_page_numbers: true,
    show_co_bloom: true,
    is_default: false,
  });

  const loadTemplates = async (selectId?: number) => {
    const list = await apiFetch<PaperTemplate[]>("/templates");
    setTemplates(list);
    const target =
      (selectId ? list.find((t) => t.id === selectId) : null) ||
      selected ||
      list[0] ||
      null;
    if (target) {
      setSelected(target);
      setForm({
        name: target.name,
        university_name: target.university_name,
        university_subtitle: target.university_subtitle,
        exam_name: target.exam_name,
        header_text: target.header_text,
        footer_text: target.footer_text,
        instructions_raw: target.instructions.join("\n"),
        show_page_numbers: target.show_page_numbers,
        show_co_bloom: target.show_co_bloom,
        is_default: target.is_default,
      });
    }
  };

  useEffect(() => {
    loadTemplates().catch((e) => setError(e.message));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBanner("");
    const payload = {
      name: form.name,
      university_name: form.university_name,
      university_subtitle: form.university_subtitle,
      exam_name: form.exam_name,
      header_text: form.header_text,
      footer_text: form.footer_text,
      instructions: form.instructions_raw
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean),
      show_page_numbers: form.show_page_numbers,
      show_co_bloom: form.show_co_bloom,
      is_default: form.is_default,
    };

    try {
      if (selected) {
        const updated = await apiFetch<PaperTemplate>(
          `/templates/${selected.id}`,
          { method: "PUT", body: JSON.stringify(payload) }
        );
        setBanner("Template updated.");
        await loadTemplates(updated.id);
      } else {
        const created = await apiFetch<PaperTemplate>("/templates", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        setBanner("New university template created.");
        await loadTemplates(created.id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save template");
    }
  };

  const handleUpload = async (
    kind: "logo" | "docx",
    file: File | undefined
  ) => {
    if (!selected || !file) return;
    setError("");
    const fd = new FormData();
    fd.append("file", file);
    const token = getStoredToken();
    const res = await fetch(`${API_BASE}/templates/${selected.id}/${kind}`, {
      method: "POST",
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: fd,
    });
    if (!res.ok) {
      setError(`Upload failed (${res.status})`);
      return;
    }
    setBanner(
      kind === "logo"
        ? "University logo uploaded to template."
        : "Custom DOCX template uploaded."
    );
    await loadTemplates(selected.id);
  };

  const handleNewMode = () => {
    setSelected(null);
    setForm({
      name: "New University Format",
      university_name: "UNIVERSITY NAME",
      university_subtitle: "Department of Engineering",
      exam_name: "MID SEMESTER EXAMINATION",
      header_text: "",
      footer_text: "Confidential — University Examination Cell",
      instructions_raw:
        "Answer all questions.\nFigures to the right indicate full marks.",
      show_page_numbers: true,
      show_co_bloom: true,
      is_default: false,
    });
  };

  const handleDelete = async (id: number) => {
    await apiFetch(`/templates/${id}`, { method: "DELETE" });
    setSelected(null);
    await loadTemplates();
  };

  return (
    <AppShell
      title="University DOCX & PDF Templates"
      subtitle="Configure university branding, logos, instructions, headers/footers, and custom .docx placeholder templates"
      actions={
        <button
          onClick={handleNewMode}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 text-white text-xs font-semibold cursor-pointer"
        >
          <Plus className="w-4 h-4" /> New Template
        </button>
      }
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
        {/* Template Selector */}
        <div className="lg:col-span-4 space-y-3">
          {templates.map((t) => (
            <div
              key={t.id}
              onClick={() => {
                setSelected(t);
                setForm({
                  name: t.name,
                  university_name: t.university_name,
                  university_subtitle: t.university_subtitle,
                  exam_name: t.exam_name,
                  header_text: t.header_text,
                  footer_text: t.footer_text,
                  instructions_raw: t.instructions.join("\n"),
                  show_page_numbers: t.show_page_numbers,
                  show_co_bloom: t.show_co_bloom,
                  is_default: t.is_default,
                });
              }}
              className={`rounded-2xl p-4 cursor-pointer transition ${
                selected?.id === t.id
                  ? "ai-glass ai-glow-border"
                  : "ai-glass hover:border-white/25"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-white">
                  {t.name}
                </span>
                {t.is_default && (
                  <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-400/30">
                    DEFAULT
                  </span>
                )}
              </div>
              <div className="text-xs text-slate-400 mt-1">
                {t.university_name}
              </div>
              <div className="flex items-center justify-between mt-3 text-[11px] text-slate-400">
                <span>{t.exam_name}</span>
                {templates.length > 1 && (
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDelete(t.id);
                    }}
                    className="text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>
          ))}

          {/* Placeholder Reference Card */}
          <div className="ai-glass rounded-2xl p-4 space-y-2">
            <div className="text-xs font-mono text-cyan-300 uppercase">
              Custom .DOCX Placeholders
            </div>
            <p className="text-[11px] text-slate-400">
              Upload a `.docx` file containing any of these tags and our engine
              populates them dynamically:
            </p>
            <div className="flex flex-wrap gap-1.5 text-[10px] font-mono text-violet-200">
              {[
                "{{UNIVERSITY_NAME}}",
                "{{EXAM_NAME}}",
                "{{COURSE_CODE}}",
                "{{COURSE_NAME}}",
                "{{SEMESTER}}",
                "{{DURATION}}",
                "{{TOTAL_MARKS}}",
              ].map((tag) => (
                <span
                  key={tag}
                  className="px-2 py-0.5 rounded bg-slate-900 border border-white/10"
                >
                  {tag}
                </span>
              ))}
            </div>
          </div>
        </div>

        {/* Editor & Live Header Preview */}
        <div className="lg:col-span-8 space-y-6">
          <form
            onSubmit={handleSave}
            className="ai-glass rounded-2xl p-6 space-y-4"
          >
            <div className="text-sm font-bold text-white flex items-center gap-2">
              <FileText className="w-4 h-4 text-cyan-300" />
              {selected ? `Edit Template: ${selected.name}` : "Create Template"}
            </div>

            <div className="grid sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Template Name
                </label>
                <input
                  required
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  University Name
                </label>
                <input
                  required
                  value={form.university_name}
                  onChange={(e) =>
                    setForm({ ...form, university_name: e.target.value })
                  }
                  className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  University Subtitle
                </label>
                <input
                  value={form.university_subtitle}
                  onChange={(e) =>
                    setForm({ ...form, university_subtitle: e.target.value })
                  }
                  className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Examination Heading
                </label>
                <input
                  value={form.exam_name}
                  onChange={(e) =>
                    setForm({ ...form, exam_name: e.target.value })
                  }
                  className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Page Header Text
                </label>
                <input
                  value={form.header_text}
                  onChange={(e) =>
                    setForm({ ...form, header_text: e.target.value })
                  }
                  className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  Page Footer Text
                </label>
                <input
                  value={form.footer_text}
                  onChange={(e) =>
                    setForm({ ...form, footer_text: e.target.value })
                  }
                  className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                />
              </div>
            </div>

            <div>
              <label className="block text-[11px] text-slate-400 mb-1">
                Instructions (One per line)
              </label>
              <textarea
                rows={3}
                value={form.instructions_raw}
                onChange={(e) =>
                  setForm({ ...form, instructions_raw: e.target.value })
                }
                className="w-full p-3 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
              />
            </div>

            <div className="flex flex-wrap gap-5 text-xs text-slate-300">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.show_page_numbers}
                  onChange={(e) =>
                    setForm({ ...form, show_page_numbers: e.target.checked })
                  }
                  className="accent-cyan-400"
                />
                Show Page Numbers
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.show_co_bloom}
                  onChange={(e) =>
                    setForm({ ...form, show_co_bloom: e.target.checked })
                  }
                  className="accent-cyan-400"
                />
                Show [CO | Bloom] Column
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={form.is_default}
                  onChange={(e) =>
                    setForm({ ...form, is_default: e.target.checked })
                  }
                  className="accent-cyan-400"
                />
                Set as Default Template
              </label>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-white/10">
              {selected && (
                <div className="flex flex-wrap gap-2">
                  <label className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/15 text-xs text-slate-200 cursor-pointer">
                    <ImageIcon className="w-3.5 h-3.5 text-cyan-300" />
                    {selected.logo_path ? "Replace Logo" : "Upload Logo"}
                    <input
                      type="file"
                      accept="image/*"
                      className="hidden"
                      onChange={(e) =>
                        handleUpload("logo", e.target.files?.[0])
                      }
                    />
                  </label>
                  <label className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/15 text-xs text-slate-200 cursor-pointer">
                    <Upload className="w-3.5 h-3.5 text-violet-300" />
                    {selected.docx_template_path
                      ? "Replace .DOCX"
                      : "Upload .DOCX Template"}
                    <input
                      type="file"
                      accept=".docx"
                      className="hidden"
                      onChange={(e) =>
                        handleUpload("docx", e.target.files?.[0])
                      }
                    />
                  </label>
                </div>
              )}

              <button
                type="submit"
                className="px-5 py-2 rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 text-white text-xs font-semibold cursor-pointer ml-auto"
              >
                {selected ? "Update Template" : "Create Template"}
              </button>
            </div>
          </form>

          {/* Live Header Preview */}
          <div className="bg-white text-slate-900 rounded-2xl p-6 shadow-xl">
            <div className="text-[10px] font-mono uppercase text-slate-400 mb-2 flex items-center gap-1">
              <CheckCircle2 className="w-3 h-3 text-emerald-500" /> Live
              Header Preview
            </div>
            <div className="text-center border-b-2 border-slate-800 pb-3">
              <div className="text-lg font-extrabold uppercase">
                {form.university_name}
              </div>
              {form.university_subtitle && (
                <div className="text-xs text-slate-600">
                  {form.university_subtitle}
                </div>
              )}
              <div className="text-xs font-bold uppercase mt-1.5">
                {form.exam_name} — 2026-27
              </div>
            </div>
            <div className="flex justify-between text-[11px] text-slate-500 mt-3 pt-2 border-t border-slate-200">
              <span>{form.footer_text}</span>
              {form.show_page_numbers && <span>Page 1 of 2</span>}
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
