"use client";

import React from "react";

const STATUS_STYLES: Record<string, string> = {
  Approved: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  Finalized: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  Validated: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
  Under_Validation: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  AI_Corrected: "bg-violet-500/15 text-violet-300 border-violet-500/30",
  Draft: "bg-slate-500/20 text-slate-300 border-slate-500/30",
  Invalid: "bg-rose-500/15 text-rose-300 border-rose-500/35",
  Rejected: "bg-red-500/15 text-red-300 border-red-500/30",
  Archived: "bg-amber-500/15 text-amber-300 border-amber-500/30",
};

const BLOOM_STYLES: Record<string, string> = {
  Remember: "bg-slate-500/20 text-slate-200 border-slate-400/30",
  Understand: "bg-sky-500/15 text-sky-300 border-sky-400/30",
  Apply: "bg-indigo-500/15 text-indigo-300 border-indigo-400/30",
  Analyze: "bg-violet-500/15 text-violet-300 border-violet-400/30",
  Evaluate: "bg-fuchsia-500/15 text-fuchsia-300 border-fuchsia-400/30",
  Create: "bg-cyan-500/15 text-cyan-200 border-cyan-400/35",
};

export function StatusBadge({ status }: { status: string }) {
  const cls =
    STATUS_STYLES[status] || "bg-slate-500/20 text-slate-300 border-slate-500/30";
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-mono border ${cls}`}
    >
      <span className="w-1.5 h-1.5 rounded-full bg-current" />
      {status.replace(/_/g, " ")}
    </span>
  );
}

export function BloomBadge({ level }: { level: string }) {
  const cls =
    BLOOM_STYLES[level] || "bg-slate-500/20 text-slate-300 border-slate-500/30";
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium border ${cls}`}
    >
      {level}
    </span>
  );
}
