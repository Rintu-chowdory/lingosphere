import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { CourseCard, EmptyState, Skeleton } from "../components/ui";
import { useToast } from "../components/Toast";

const SKILL_FILTERS = [
  { key: "", label: "All skills" },
  { key: "vocab", label: "🔤 Vocabulary" },
  { key: "grammar", label: "✍️ Grammar" },
  { key: "listening", label: "🎧 Listening" },
  { key: "shadowing", label: "🎤 Speaking" },
];

export default function Courses() {
  const toast = useToast();
  const [languages, setLanguages] = useState([]);
  const [courses, setCourses] = useState([]);
  const [enrolledLangIds, setEnrolledLangIds] = useState(new Set());
  const [active, setActive] = useState("ja");
  const [skill, setSkill] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  async function load() {
    const [langs, crs, enrollments] = await Promise.all([api.languages(), api.courses(), api.enrollments()]);
    setLanguages(langs);
    setCourses(crs);
    setEnrolledLangIds(new Set(enrollments.map((enrollment) => enrollment.language.id)));
    setLoading(false);
  }

  useEffect(() => {
    load().catch((error) => {
      toast.push(error.message, "error");
      setLoading(false);
    });
  }, [toast]);

  const visible = useMemo(() => {
    const needle = search.trim().toLowerCase();
    return courses.filter((course) => {
      if (active && course.language.code !== active) return false;
      if (skill && !(course.skills || []).includes(skill)) return false;
      if (needle) {
        const haystack = `${course.title} ${course.subtitle} ${course.description} ${course.language.name}`.toLowerCase();
        if (!haystack.includes(needle)) return false;
      }
      return true;
    });
  }, [courses, active, skill, search]);

  async function enroll(course) {
    try {
      await api.enroll({ language_id: course.language.id, current_level: course.level });
      toast.push(`Enrolled in ${course.language.name}! 🎉`, "success");
      await load();
    } catch (error) {
      toast.push(error.message, "error");
    }
  }

  if (loading) {
    return (
      <div className="page">
        <div className="panel"><Skeleton lines={3} height={18} /></div>
        <div className="course-grid">
          <div className="panel"><Skeleton lines={4} /></div>
          <div className="panel"><Skeleton lines={4} /></div>
        </div>
      </div>
    );
  }

  const activeLang = languages.find((language) => language.code === active);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Course library</h1>
          <p className="muted">Leveled courses aligned to CEFR, JLPT, TOPIK and HSK. Pick a language to begin.</p>
        </div>
        <div className="row gap8 wrap">
          <input
            className="search-input"
            placeholder="Search courses…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            aria-label="Search courses"
          />
          <select className="mini-select" value={skill} onChange={(event) => setSkill(event.target.value)} aria-label="Filter by skill">
            {SKILL_FILTERS.map((option) => (
              <option key={option.key} value={option.key}>{option.label}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="lang-tabs">
        <button className={`lang-tab${active === "" ? " active" : ""}`} onClick={() => setActive("")}>
          <span className="lang-flag">🌐</span>
          <span className="lang-name">All</span>
        </button>
        {languages.map((language) => (
          <button
            key={language.code}
            className={`lang-tab${active === language.code ? " active" : ""}`}
            onClick={() => setActive(language.code)}
          >
            <span className="lang-flag">{language.flag}</span>
            <span className="lang-name">{language.name}</span>
            {enrolledLangIds.has(language.id) ? <span className="enrolled-dot" title="Enrolled" /> : null}
          </button>
        ))}
      </div>

      {activeLang ? (
        <div className="lang-banner">
          <span className="banner-flag">{activeLang.flag}</span>
          <div>
            <h2>{activeLang.name} <span className="muted">{activeLang.native_name}</span></h2>
            <p className="muted small">
              {activeLang.description} · Script: {activeLang.script} · {activeLang.speakers}
            </p>
          </div>
          {!enrolledLangIds.has(activeLang.id) ? (
            <button className="primary-btn" onClick={() => enroll({ language: activeLang, level: "A1" })}>
              Start learning
            </button>
          ) : <span className="pill ok">Enrolled ✓</span>}
        </div>
      ) : null}

      {visible.length ? (
        <div className="course-grid">
          {visible.map((course) => (
            <CourseCard key={course.id} course={course} enrolled={enrolledLangIds.has(course.language.id)} onEnroll={enroll} />
          ))}
        </div>
      ) : (
        <EmptyState
          icon="🔍"
          title="No courses match those filters"
          hint="Try a different language, skill or search term."
          action={<button className="ghost-btn" onClick={() => { setSearch(""); setSkill(""); setActive(""); }}>Clear filters</button>}
        />
      )}
    </div>
  );
}
