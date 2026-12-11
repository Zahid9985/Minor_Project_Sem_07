"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  BrainCircuit,
  CheckCircle2,
  Cpu,
  Lock,
  Mail,
  Shield,
  Sparkles,
  User as UserIcon,
} from "lucide-react";
import { useAuth } from "@/lib/auth";

const DEMO_PERSONAS = [
  {
    role: "faculty" as const,
    label: "Faculty Setter",
    name: "Prof. Aarav Mehta",
    email: "faculty@university.edu",
    pass: "faculty123",
    desc: "Create questions, run AI validation, build blueprints & generate papers.",
    accent: "from-cyan-500/20 to-blue-600/20 border-cyan-400/30",
  },
  {
    role: "admin" as const,
    label: "COE Administrator",
    name: "Dr. Eleanor Vance",
    email: "admin@university.edu",
    pass: "admin123",
    desc: "Manage users, courses, DOCX templates, AI providers & audit logs.",
    accent: "from-fuchsia-500/20 to-violet-600/20 border-fuchsia-400/30",
  },
  {
    role: "reviewer" as const,
    label: "IQAC Reviewer",
    name: "Dr. Kavita Iyer",
    email: "reviewer@university.edu",
    pass: "reviewer123",
    desc: "Audit question quality, approve banks & finalize examination papers.",
    accent: "from-emerald-500/20 to-teal-600/20 border-emerald-400/30",
  },
];

export default function LoginPage() {
  const router = useRouter();
  const { login, register } = useAuth();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("faculty@university.edu");
  const [password, setPassword] = useState("faculty123");
  const [role, setRole] = useState<"admin" | "faculty" | "reviewer">("faculty");
  const [department, setDepartment] = useState("Computer Science & Engineering");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register({ name, email, password, role, department });
      }
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  const quickLogin = async (personaEmail: string, personaPass: string) => {
    setError("");
    setSubmitting(true);
    try {
      await login(personaEmail, personaPass);
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen neural-grid flex items-center justify-center p-4 lg:p-10 relative overflow-hidden">
      {/* Ambient neural orbs */}
      <div className="pointer-events-none fixed -top-32 -left-32 w-96 h-96 rounded-full bg-violet-600/20 blur-[120px]" />
      <div className="pointer-events-none fixed -bottom-32 -right-32 w-96 h-96 rounded-full bg-cyan-500/20 blur-[120px]" />

      <div className="w-full max-w-6xl grid lg:grid-cols-12 gap-8 items-center">
        {/* Left AI Hero */}
        <div className="lg:col-span-7 space-y-6">
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-violet-500/15 border border-violet-400/30 text-xs font-mono text-violet-200">
            <Sparkles className="w-3.5 h-3.5 text-cyan-300" />
            AI-ASSISTED UNIVERSITY EXAMINATION INTELLIGENCE
          </div>

          <h1
            className="text-4xl lg:text-5xl font-bold tracking-tight text-white leading-tight"
            style={{ fontFamily: "var(--font-space)" }}
          >
            SynapseExam{" "}
            <span className="bg-gradient-to-r from-cyan-300 via-violet-400 to-fuchsia-400 bg-clip-text text-transparent">
              AI Studio
            </span>
          </h1>

          <p className="text-slate-300 text-base lg:text-lg max-w-xl leading-relaxed">
            An intelligent academic decision-support platform combining{" "}
            <span className="text-cyan-300 font-medium">
              hybrid NLP validation
            </span>
            ,{" "}
            <span className="text-violet-300 font-medium">
              pgvector semantic duplicate detection
            </span>
            , deterministic blueprint balancing, and automated{" "}
            <span className="text-emerald-300 font-medium">DOCX &amp; PDF</span>{" "}
            university paper publishing.
          </p>

          <div className="grid sm:grid-cols-2 gap-3 pt-2">
            {[
              "9-Point AI Question Quality & Bloom Audit",
              "Exact + Vector Semantic Duplicate Scanner",
              "Deterministic Blueprint Marks & CO Solver",
              "University Template DOCX & PDF Automation",
            ].map((feat) => (
              <div
                key={feat}
                className="flex items-center gap-2.5 text-sm text-slate-300 bg-white/[0.03] border border-white/10 rounded-xl px-3.5 py-2.5"
              >
                <CheckCircle2 className="w-4 h-4 text-cyan-400 shrink-0" />
                <span>{feat}</span>
              </div>
            ))}
          </div>

          {/* 1-Click Demo Personas */}
          <div className="pt-3">
            <div className="text-xs font-mono uppercase tracking-wider text-slate-400 mb-3 flex items-center gap-2">
              <Cpu className="w-3.5 h-3.5 text-cyan-400" /> Quick-Access Role
              Personas (Pre-Seeded University Workspace)
            </div>
            <div className="grid sm:grid-cols-3 gap-3">
              {DEMO_PERSONAS.map((p) => (
                <button
                  key={p.email}
                  type="button"
                  disabled={submitting}
                  onClick={() => quickLogin(p.email, p.pass)}
                  className={`text-left rounded-2xl p-4 bg-gradient-to-br ${p.accent} border hover:scale-[1.02] transition-all cursor-pointer disabled:opacity-50`}
                >
                  <div className="text-[11px] font-mono uppercase text-white/80">
                    {p.label}
                  </div>
                  <div className="text-sm font-semibold text-white mt-0.5">
                    {p.name}
                  </div>
                  <p className="text-[11px] text-slate-300 mt-1.5 leading-snug">
                    {p.desc}
                  </p>
                  <div className="mt-3 text-[11px] font-mono text-cyan-200 flex items-center gap-1">
                    Enter Studio <ArrowRight className="w-3 h-3" />
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Right Auth Card */}
        <div className="lg:col-span-5">
          <div className="ai-glass ai-glow-border rounded-3xl p-7 lg:p-8">
            <div className="flex items-center justify-between mb-6">
              <div className="flex items-center gap-2.5">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-600 to-cyan-500 flex items-center justify-center">
                  <BrainCircuit className="w-5 h-5 text-white" />
                </div>
                <div>
                  <h2 className="text-lg font-bold text-white">
                    {mode === "login" ? "Faculty Portal Sign In" : "Create Account"}
                  </h2>
                  <p className="text-xs text-slate-400">
                    Role-based authenticated workspace
                  </p>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-slate-900/90 border border-white/10 mb-6">
              <button
                type="button"
                onClick={() => setMode("login")}
                className={`py-2 text-xs font-semibold rounded-lg transition ${
                  mode === "login"
                    ? "bg-gradient-to-r from-violet-600 to-cyan-500 text-white"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => setMode("register")}
                className={`py-2 text-xs font-semibold rounded-lg transition ${
                  mode === "register"
                    ? "bg-gradient-to-r from-violet-600 to-cyan-500 text-white"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                Register
              </button>
            </div>

            {error && (
              <div className="mb-4 rounded-xl bg-rose-500/15 border border-rose-500/30 px-4 py-3 text-xs text-rose-200">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === "register" && (
                <>
                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">
                      Full Name
                    </label>
                    <div className="relative">
                      <UserIcon className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                      <input
                        type="text"
                        required
                        value={name}
                        onChange={(e) => setName(e.target.value)}
                        placeholder="Prof. John Doe"
                        className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-slate-950/70 border border-white/15 text-sm text-white focus:outline-none focus:border-cyan-400"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-medium text-slate-300 mb-1.5">
                        Role
                      </label>
                      <select
                        value={role}
                        onChange={(e) =>
                          setRole(e.target.value as "admin" | "faculty" | "reviewer")
                        }
                        className="w-full px-3 py-2.5 rounded-xl bg-slate-950/70 border border-white/15 text-sm text-white focus:outline-none focus:border-cyan-400"
                      >
                        <option value="faculty">Faculty</option>
                        <option value="reviewer">Reviewer</option>
                        <option value="admin">Admin</option>
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-medium text-slate-300 mb-1.5">
                        Department
                      </label>
                      <input
                        type="text"
                        value={department}
                        onChange={(e) => setDepartment(e.target.value)}
                        className="w-full px-3 py-2.5 rounded-xl bg-slate-950/70 border border-white/15 text-sm text-white focus:outline-none focus:border-cyan-400"
                      />
                    </div>
                  </div>
                </>
              )}

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  University Email
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-slate-950/70 border border-white/15 text-sm text-white focus:outline-none focus:border-cyan-400"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">
                  Password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-slate-950/70 border border-white/15 text-sm text-white focus:outline-none focus:border-cyan-400"
                  />
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full py-3 rounded-xl bg-gradient-to-r from-violet-600 via-indigo-600 to-cyan-500 hover:brightness-110 text-white font-semibold text-sm shadow-lg shadow-violet-600/25 transition flex items-center justify-center gap-2 cursor-pointer disabled:opacity-60"
              >
                <Shield className="w-4 h-4" />
                {submitting
                  ? "Authenticating..."
                  : mode === "login"
                  ? "Enter SynapseExam Studio"
                  : "Register & Enter Studio"}
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
