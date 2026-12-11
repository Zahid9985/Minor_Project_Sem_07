"use client";

import React, { useEffect, useState } from "react";
import {
  BookOpen,
  Layers,
  Plus,
  Sparkles,
  Target,
  Trash2,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, Course, CourseOutcome, Unit } from "@/lib/api";

export default function CoursesPage() {
  const [courses, setCourses] = useState<Course[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState<number | null>(null);
  const [outcomes, setOutcomes] = useState<CourseOutcome[]>([]);
  const [units, setUnits] = useState<Unit[]>([]);
  const [showNewCourse, setShowNewCourse] = useState(false);
  const [error, setError] = useState("");

  // Course form
  const [courseForm, setCourseForm] = useState({
    course_code: "",
    course_name: "",
    programme: "B.Tech CSE",
    semester: 5,
    academic_year: "2026-27",
    department: "Computer Science & Engineering",
    credits: 4,
    exam_type: "End Semester Examination",
    total_marks: 70,
    duration_minutes: 180,
  });

  // CO form
  const [coCode, setCoCode] = useState("");
  const [coDesc, setCoDesc] = useState("");

  // Unit form
  const [unitNumber, setUnitNumber] = useState(1);
  const [unitTitle, setUnitTitle] = useState("");
  const [unitTopicsText, setUnitTopicsText] = useState("");

  const loadCourses = async (selectId?: number) => {
    const list = await apiFetch<Course[]>("/courses");
    setCourses(list);
    if (selectId) {
      setSelectedCourseId(selectId);
    } else if (list.length > 0 && !selectedCourseId) {
      setSelectedCourseId(list[0].id);
    }
  };

  const loadCourseDetails = async (cid: number) => {
    const [coList, unitList] = await Promise.all([
      apiFetch<CourseOutcome[]>(`/courses/${cid}/outcomes`),
      apiFetch<Unit[]>(`/courses/${cid}/units`),
    ]);
    setOutcomes(coList);
    setUnits(unitList);
    setUnitNumber(unitList.length + 1);
    setCoCode(`CO${coList.length + 1}`);
  };

  useEffect(() => {
    loadCourses().catch((e) => setError(e.message));
  }, []);

  useEffect(() => {
    if (selectedCourseId) {
      loadCourseDetails(selectedCourseId).catch((e) => setError(e.message));
    }
  }, [selectedCourseId]);

  const selectedCourse = courses.find((c) => c.id === selectedCourseId) || null;

  const handleCreateCourse = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const created = await apiFetch<Course>("/courses", {
        method: "POST",
        body: JSON.stringify(courseForm),
      });
      setShowNewCourse(false);
      setCourseForm({ ...courseForm, course_code: "", course_name: "" });
      await loadCourses(created.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create course");
    }
  };

  const handleAddCO = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCourseId) return;
    setError("");
    try {
      await apiFetch(`/courses/${selectedCourseId}/outcomes`, {
        method: "POST",
        body: JSON.stringify({ co_code: coCode, description: coDesc }),
      });
      setCoDesc("");
      await loadCourseDetails(selectedCourseId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add CO");
    }
  };

  const handleDeleteCO = async (coId: number) => {
    if (!selectedCourseId) return;
    await apiFetch(`/courses/${selectedCourseId}/outcomes/${coId}`, {
      method: "DELETE",
    });
    await loadCourseDetails(selectedCourseId);
  };

  const handleAddUnit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedCourseId) return;
    setError("");
    const topics = unitTopicsText
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);
    if (topics.length === 0) {
      setError("Enter at least one topic separated by commas.");
      return;
    }
    try {
      await apiFetch(`/courses/${selectedCourseId}/units`, {
        method: "POST",
        body: JSON.stringify({
          unit_number: Number(unitNumber),
          unit_title: unitTitle,
          topics,
        }),
      });
      setUnitTitle("");
      setUnitTopicsText("");
      await loadCourseDetails(selectedCourseId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add Unit");
    }
  };

  const handleDeleteUnit = async (uid: number) => {
    if (!selectedCourseId) return;
    await apiFetch(`/courses/${selectedCourseId}/units/${uid}`, {
      method: "DELETE",
    });
    await loadCourseDetails(selectedCourseId);
  };

  return (
    <AppShell
      title="Courses & Syllabus Studio"
      subtitle="Configure university courses, Course Outcomes (COs), and Unit/Topic knowledge graphs for AI validation"
      actions={
        <button
          onClick={() => setShowNewCourse(true)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 text-white text-xs font-semibold shadow-lg shadow-violet-600/20 hover:brightness-110 transition cursor-pointer"
        >
          <Plus className="w-4 h-4" /> New Course
        </button>
      }
    >
      {error && (
        <div className="mb-4 rounded-xl bg-rose-500/15 border border-rose-500/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Course List */}
        <div className="lg:col-span-4 space-y-3">
          <div className="text-xs font-mono uppercase tracking-wider text-slate-400 px-1">
            Registered Courses ({courses.length})
          </div>
          {courses.map((c) => {
            const active = c.id === selectedCourseId;
            return (
              <button
                key={c.id}
                onClick={() => setSelectedCourseId(c.id)}
                className={`w-full text-left rounded-2xl p-4 transition-all cursor-pointer ${
                  active
                    ? "ai-glass ai-glow-border"
                    : "ai-glass opacity-80 hover:opacity-100"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs px-2.5 py-0.5 rounded-md bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                    {c.course_code}
                  </span>
                  <span className="text-[11px] text-slate-400">
                    {c.credits} Credits
                  </span>
                </div>
                <div className="text-base font-semibold text-white mt-2">
                  {c.course_name}
                </div>
                <div className="text-xs text-slate-400 mt-1">
                  {c.programme} • Sem {c.semester} • {c.total_marks} Marks
                </div>
              </button>
            );
          })}
        </div>

        {/* Selected Course Outcomes & Units */}
        <div className="lg:col-span-8 space-y-6">
          {selectedCourse ? (
            <>
              <div className="ai-glass rounded-2xl p-6">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2 text-xs font-mono text-cyan-300">
                      <BookOpen className="w-4 h-4" />
                      {selectedCourse.course_code} • {selectedCourse.department}
                    </div>
                    <h2 className="text-2xl font-bold text-white mt-1">
                      {selectedCourse.course_name}
                    </h2>
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs font-mono">
                    <span className="px-3 py-1.5 rounded-lg bg-white/5 border border-white/10">
                      {selectedCourse.exam_type}
                    </span>
                    <span className="px-3 py-1.5 rounded-lg bg-violet-500/15 text-violet-200 border border-violet-400/25">
                      {selectedCourse.total_marks} Marks /{" "}
                      {selectedCourse.duration_minutes} mins
                    </span>
                  </div>
                </div>
              </div>

              {/* Course Outcomes */}
              <div className="ai-glass rounded-2xl p-6 space-y-4">
                <div className="flex items-center gap-2 text-sm font-semibold text-white">
                  <Target className="w-4 h-4 text-cyan-300" /> Course Outcomes
                  (COs)
                </div>

                <div className="space-y-2">
                  {outcomes.map((co) => (
                    <div
                      key={co.id}
                      className="flex items-start justify-between gap-3 rounded-xl bg-white/[0.03] border border-white/10 px-4 py-3"
                    >
                      <div className="flex items-start gap-3">
                        <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-violet-500/20 text-violet-200 border border-violet-400/30 shrink-0">
                          {co.co_code}
                        </span>
                        <p className="text-sm text-slate-200">
                          {co.description}
                        </p>
                      </div>
                      <button
                        onClick={() => handleDeleteCO(co.id)}
                        className="text-slate-500 hover:text-rose-400 p-1"
                        title="Remove CO"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  ))}
                </div>

                <form
                  onSubmit={handleAddCO}
                  className="grid sm:grid-cols-12 gap-2.5 pt-2 border-t border-white/10"
                >
                  <input
                    required
                    value={coCode}
                    onChange={(e) => setCoCode(e.target.value)}
                    placeholder="CO5"
                    className="sm:col-span-2 px-3 py-2 rounded-xl bg-slate-950/70 border border-white/15 text-xs text-white font-mono"
                  />
                  <input
                    required
                    value={coDesc}
                    onChange={(e) => setCoDesc(e.target.value)}
                    placeholder="Describe expected student learning outcome..."
                    className="sm:col-span-8 px-3 py-2 rounded-xl bg-slate-950/70 border border-white/15 text-xs text-white"
                  />
                  <button
                    type="submit"
                    className="sm:col-span-2 px-3 py-2 rounded-xl bg-cyan-500/20 hover:bg-cyan-500/30 border border-cyan-400/30 text-cyan-200 text-xs font-semibold cursor-pointer"
                  >
                    + Add CO
                  </button>
                </form>
              </div>

              {/* Units & Topics */}
              <div className="ai-glass rounded-2xl p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-sm font-semibold text-white">
                    <Layers className="w-4 h-4 text-violet-300" /> Syllabus
                    Units &amp; Topics
                  </div>
                  <span className="text-[11px] font-mono text-slate-400 flex items-center gap-1">
                    <Sparkles className="w-3 h-3 text-cyan-300" /> Used by AI
                    Syllabus Validator
                  </span>
                </div>

                <div className="grid sm:grid-cols-2 gap-3">
                  {units.map((u) => (
                    <div
                      key={u.id}
                      className="rounded-xl bg-white/[0.03] border border-white/10 p-4 space-y-2.5"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="text-[11px] font-mono text-cyan-300">
                            UNIT {u.unit_number}
                          </div>
                          <div className="text-sm font-semibold text-white">
                            {u.unit_title}
                          </div>
                        </div>
                        <button
                          onClick={() => handleDeleteUnit(u.id)}
                          className="text-slate-500 hover:text-rose-400 p-1"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {u.topics.map((t) => (
                          <span
                            key={t}
                            className="text-[11px] px-2 py-0.5 rounded-md bg-slate-900 text-slate-300 border border-white/10"
                          >
                            {t}
                          </span>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>

                <form
                  onSubmit={handleAddUnit}
                  className="grid sm:grid-cols-12 gap-2.5 pt-2 border-t border-white/10"
                >
                  <input
                    type="number"
                    min={1}
                    required
                    value={unitNumber}
                    onChange={(e) => setUnitNumber(Number(e.target.value))}
                    className="sm:col-span-2 px-3 py-2 rounded-xl bg-slate-950/70 border border-white/15 text-xs text-white font-mono"
                    placeholder="Unit #"
                  />
                  <input
                    required
                    value={unitTitle}
                    onChange={(e) => setUnitTitle(e.target.value)}
                    placeholder="Unit Title (e.g. Heuristic Search)"
                    className="sm:col-span-4 px-3 py-2 rounded-xl bg-slate-950/70 border border-white/15 text-xs text-white"
                  />
                  <input
                    required
                    value={unitTopicsText}
                    onChange={(e) => setUnitTopicsText(e.target.value)}
                    placeholder="Topics comma-separated (BFS, DFS, A*)"
                    className="sm:col-span-4 px-3 py-2 rounded-xl bg-slate-950/70 border border-white/15 text-xs text-white"
                  />
                  <button
                    type="submit"
                    className="sm:col-span-2 px-3 py-2 rounded-xl bg-violet-500/20 hover:bg-violet-500/30 border border-violet-400/30 text-violet-200 text-xs font-semibold cursor-pointer"
                  >
                    + Add Unit
                  </button>
                </form>
              </div>
            </>
          ) : (
            <div className="ai-glass rounded-2xl p-10 text-center text-slate-400 text-sm">
              Select or create a course to configure its syllabus.
            </div>
          )}
        </div>
      </div>

      {/* New Course Modal */}
      {showNewCourse && (
        <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="ai-glass ai-glow-border rounded-2xl w-full max-w-xl p-6 space-y-4">
            <h3 className="text-lg font-bold text-white">Create New Course</h3>
            <form onSubmit={handleCreateCourse} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <input
                  required
                  placeholder="Course Code (e.g. CS601)"
                  value={courseForm.course_code}
                  onChange={(e) =>
                    setCourseForm({ ...courseForm, course_code: e.target.value })
                  }
                  className="px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-sm text-white"
                />
                <input
                  required
                  placeholder="Course Name"
                  value={courseForm.course_name}
                  onChange={(e) =>
                    setCourseForm({ ...courseForm, course_name: e.target.value })
                  }
                  className="px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-sm text-white"
                />
              </div>
              <div className="grid grid-cols-3 gap-3">
                <input
                  required
                  placeholder="Programme"
                  value={courseForm.programme}
                  onChange={(e) =>
                    setCourseForm({ ...courseForm, programme: e.target.value })
                  }
                  className="px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-sm text-white"
                />
                <input
                  type="number"
                  min={1}
                  max={12}
                  placeholder="Semester"
                  value={courseForm.semester}
                  onChange={(e) =>
                    setCourseForm({
                      ...courseForm,
                      semester: Number(e.target.value),
                    })
                  }
                  className="px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-sm text-white"
                />
                <input
                  required
                  placeholder="Academic Year"
                  value={courseForm.academic_year}
                  onChange={(e) =>
                    setCourseForm({
                      ...courseForm,
                      academic_year: e.target.value,
                    })
                  }
                  className="px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-sm text-white"
                />
              </div>
              <div className="grid grid-cols-3 gap-3">
                <input
                  required
                  placeholder="Department"
                  value={courseForm.department}
                  onChange={(e) =>
                    setCourseForm({ ...courseForm, department: e.target.value })
                  }
                  className="px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-sm text-white"
                />
                <input
                  type="number"
                  placeholder="Total Marks"
                  value={courseForm.total_marks}
                  onChange={(e) =>
                    setCourseForm({
                      ...courseForm,
                      total_marks: Number(e.target.value),
                    })
                  }
                  className="px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-sm text-white"
                />
                <input
                  type="number"
                  placeholder="Duration (mins)"
                  value={courseForm.duration_minutes}
                  onChange={(e) =>
                    setCourseForm({
                      ...courseForm,
                      duration_minutes: Number(e.target.value),
                    })
                  }
                  className="px-3 py-2 rounded-xl bg-slate-950/80 border border-white/15 text-sm text-white"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowNewCourse(false)}
                  className="px-4 py-2 rounded-xl bg-white/5 text-slate-300 text-xs"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-xl bg-gradient-to-r from-violet-600 to-cyan-500 text-white text-xs font-semibold cursor-pointer"
                >
                  Create Course
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  );
}
