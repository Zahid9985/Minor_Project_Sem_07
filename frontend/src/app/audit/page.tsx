"use client";

import React, { useEffect, useState } from "react";
import {
  Cpu,
  History,
  Save,
  ShieldCheck,
  Users,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, AuditLogItem, User } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function AuditAndSettingsPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState<"audit" | "ai" | "users">("audit");
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [entityFilter, setEntityFilter] = useState("");
  const [users, setUsers] = useState<User[]>([]);

  // AI Settings
  const [aiMode, setAiMode] = useState("auto");
  const [threshold, setThreshold] = useState(0.85);
  const [openaiModel, setOpenaiModel] = useState("gpt-4o-mini");
  const [geminiModel, setGeminiModel] = useState("gemini-2.0-flash");
  const [openaiKey, setOpenaiKey] = useState("");
  const [geminiKey, setGeminiKey] = useState("");
  const [hasOpenai, setHasOpenai] = useState(false);
  const [hasGemini, setHasGemini] = useState(false);

  const [banner, setBanner] = useState("");
  const [error, setError] = useState("");

  const loadAudit = async () => {
    const q = entityFilter ? `?entity_type=${entityFilter}&limit=100` : "?limit=100";
    const list = await apiFetch<AuditLogItem[]>(`/audit${q}`);
    setLogs(list);
  };

  const loadSettings = async () => {
    const s = await apiFetch<{
      ai_provider_mode: string;
      duplicate_similarity_threshold: number;
      openai_model: string;
      gemini_model: string;
      has_openai_key: boolean;
      has_gemini_key: boolean;
    }>("/settings/ai");
    setAiMode(s.ai_provider_mode);
    setThreshold(s.duplicate_similarity_threshold);
    setOpenaiModel(s.openai_model);
    setGeminiModel(s.gemini_model);
    setHasOpenai(s.has_openai_key);
    setHasGemini(s.has_gemini_key);
  };

  const loadUsers = async () => {
    if (user?.role !== "admin") return;
    const list = await apiFetch<User[]>("/users");
    setUsers(list);
  };

  useEffect(() => {
    loadAudit().catch(console.error);
    loadSettings().catch(console.error);
  }, [entityFilter]);

  useEffect(() => {
    if (user?.role === "admin") {
      loadUsers().catch(console.error);
    }
  }, [user]);

  const handleSaveAI = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBanner("");
    try {
      await apiFetch("/settings/ai", {
        method: "PUT",
        body: JSON.stringify({
          ai_provider_mode: aiMode,
          duplicate_similarity_threshold: Number(threshold),
          openai_model: openaiModel,
          gemini_model: geminiModel,
          openai_api_key: openaiKey || null,
          gemini_api_key: geminiKey || null,
        }),
      });
      setOpenaiKey("");
      setGeminiKey("");
      await loadSettings();
      setBanner("AI provider and duplicate threshold configuration saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update settings");
    }
  };

  const handleRoleChange = async (
    uid: number,
    newRole: "admin" | "faculty" | "reviewer"
  ) => {
    await apiFetch(`/users/${uid}`, {
      method: "PATCH",
      body: JSON.stringify({ role: newRole }),
    });
    await loadUsers();
    setBanner("User role updated.");
  };

  return (
    <AppShell
      title="Audit Trail & AI Configuration"
      subtitle="Full academic traceability logs, role-based access control, and neural engine configuration"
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

      <div className="flex flex-wrap gap-2 mb-6">
        <button
          onClick={() => setTab("audit")}
          className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold cursor-pointer ${
            tab === "audit"
              ? "bg-gradient-to-r from-violet-600 to-cyan-500 text-white"
              : "ai-glass text-slate-300"
          }`}
        >
          <History className="w-4 h-4" /> Audit Logs
        </button>
        <button
          onClick={() => setTab("ai")}
          className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold cursor-pointer ${
            tab === "ai"
              ? "bg-gradient-to-r from-violet-600 to-cyan-500 text-white"
              : "ai-glass text-slate-300"
          }`}
        >
          <Cpu className="w-4 h-4" /> AI Provider &amp; Thresholds
        </button>
        {user?.role === "admin" && (
          <button
            onClick={() => setTab("users")}
            className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold cursor-pointer ${
              tab === "users"
                ? "bg-gradient-to-r from-violet-600 to-cyan-500 text-white"
                : "ai-glass text-slate-300"
            }`}
          >
            <Users className="w-4 h-4" /> Users &amp; Roles
          </button>
        )}
      </div>

      {tab === "audit" && (
        <div className="ai-glass rounded-2xl p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-sm font-bold text-white flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-cyan-300" /> Examination
              Traceability Ledger
            </h2>
            <select
              value={entityFilter}
              onChange={(e) => setEntityFilter(e.target.value)}
              className="px-3 py-1.5 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
            >
              <option value="">All Entities</option>
              {[
                "Question",
                "QuestionPaper",
                "Blueprint",
                "Course",
                "PaperTemplate",
                "User",
                "SystemSetting",
              ].map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-white/10 text-slate-400 font-mono uppercase">
                  <th className="py-2.5 pr-4">Timestamp</th>
                  <th className="py-2.5 pr-4">Action</th>
                  <th className="py-2.5 pr-4">Entity</th>
                  <th className="py-2.5 pr-4">Performed By</th>
                  <th className="py-2.5">Metadata</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {logs.map((l) => (
                  <tr key={l.id} className="hover:bg-white/[0.02]">
                    <td className="py-3 pr-4 font-mono text-slate-400 whitespace-nowrap">
                      {new Date(l.timestamp).toLocaleString()}
                    </td>
                    <td className="py-3 pr-4 font-mono text-cyan-300 font-semibold">
                      {l.action}
                    </td>
                    <td className="py-3 pr-4 text-slate-200">
                      {l.entity_type} #{l.entity_id}
                    </td>
                    <td className="py-3 pr-4 text-slate-300">
                      {l.performer_name || `User #${l.performed_by}`}
                    </td>
                    <td className="py-3 font-mono text-[11px] text-slate-400">
                      {l.metadata_json
                        ? JSON.stringify(l.metadata_json)
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "ai" && (
        <form
          onSubmit={handleSaveAI}
          className="ai-glass ai-glow-border rounded-2xl p-6 max-w-2xl space-y-5"
        >
          <div>
            <h2 className="text-base font-bold text-white">
              AI Validation Provider &amp; Similarity Settings
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Works completely offline with Local Neural NLP or connects to
              Gemini / OpenAI structured JSON APIs when configured.
            </p>
          </div>

          <div>
            <label className="block text-xs text-slate-300 mb-1.5">
              AI Provider Mode
            </label>
            <select
              value={aiMode}
              onChange={(e) => setAiMode(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl bg-slate-950 border border-white/15 text-sm text-white"
            >
              <option value="auto">
                Auto (Use Gemini/OpenAI if key present, else Local Neural NLP)
              </option>
              <option value="local">Local Neural NLP (Offline Engine)</option>
              <option value="gemini">Google Gemini Structured JSON</option>
              <option value="openai">OpenAI GPT Structured JSON</option>
            </select>
          </div>

          <div>
            <div className="flex justify-between text-xs mb-1.5">
              <span className="text-slate-300">
                Semantic Duplicate Cosine Threshold
              </span>
              <span className="font-mono text-cyan-300 font-bold">
                {Math.round(threshold * 100)}% ({threshold})
              </span>
            </div>
            <input
              type="range"
              min={0.6}
              max={0.98}
              step={0.01}
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
          </div>

          <div className="grid sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs text-slate-300 mb-1">
                Gemini Model
              </label>
              <input
                value={geminiModel}
                onChange={(e) => setGeminiModel(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">
                Gemini API Key {hasGemini ? "(Configured)" : "(Optional)"}
              </label>
              <input
                type="password"
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                placeholder={hasGemini ? "••••••••••••" : "AIza..."}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
              />
            </div>

            <div>
              <label className="block text-xs text-slate-300 mb-1">
                OpenAI Model
              </label>
              <input
                value={openaiModel}
                onChange={(e) => setOpenaiModel(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">
                OpenAI API Key {hasOpenai ? "(Configured)" : "(Optional)"}
              </label>
              <input
                type="password"
                value={openaiKey}
                onChange={(e) => setOpenaiKey(e.target.value)}
                placeholder={hasOpenai ? "••••••••••••" : "sk-..."}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
              />
            </div>
          </div>

          <button
            type="submit"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 text-white text-xs font-semibold cursor-pointer"
          >
            <Save className="w-4 h-4" /> Save AI Settings
          </button>
        </form>
      )}

      {tab === "users" && user?.role === "admin" && (
        <div className="ai-glass rounded-2xl p-6 space-y-4">
          <h2 className="text-sm font-bold text-white">
            University User &amp; Role Management
          </h2>
          <div className="space-y-2.5">
            {users.map((u) => (
              <div
                key={u.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-white/[0.03] border border-white/10 p-4"
              >
                <div>
                  <div className="text-sm font-semibold text-white">
                    {u.name}
                  </div>
                  <div className="text-xs text-slate-400">
                    {u.email} • {u.department}
                  </div>
                </div>
                <select
                  value={u.role}
                  onChange={(e) =>
                    handleRoleChange(
                      u.id,
                      e.target.value as "admin" | "faculty" | "reviewer"
                    )
                  }
                  className="px-3 py-1.5 rounded-xl bg-slate-950 border border-white/15 text-xs text-white"
                >
                  <option value="admin">Admin</option>
                  <option value="faculty">Faculty</option>
                  <option value="reviewer">Reviewer</option>
                </select>
              </div>
            ))}
          </div>
        </div>
      )}
    </AppShell>
  );
}
