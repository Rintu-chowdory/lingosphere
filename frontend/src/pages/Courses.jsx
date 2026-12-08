import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { CourseCard, Spinner } from "../components/ui";

export default function Courses() {
  const [languages, setLanguages] = useState([]);
  const [courses, setCourses] = useState([]);
  const [enrolledLangIds, setEnrolledLangIds] = useState(new Set());
  const [active, setActive] = useState("ja");
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState("");

  async function load() {
    const [langs, crs, enrs] = await Promise.all([api.languages(), api.courses(), api.enrollments()]);
    setLanguages(langs);
    setCourses(crs);
    setEnrolledLangIds(new Set(enrs.map((e) => e.language.id)));
    setLoading(false);
  }
  useEffect(() => { load().catch(() => setLoading(false)); }, []);

  const byLang = useMemo(() => {
    const m = {};
    for (const c of courses) {
      (m[c.language.code] = m[c.language.code] || []).push(c);
    }
    return m;
  }, [courses]);

  async function enroll(course) {
    try {
      await api.enroll(course.language.id, { current_level: course.level });
      setToast(`Enrolled in ${course.language.name}! 🎉`);
      await load();
      setTimeout(() => setToast(""), 2500);
    } catch (e) {
      setToast(e.message);
      setTimeout(() => setToast(""), 2500);
    }
  }

  if (loading) return <Spinner label="Loading courses…" />;

  const activeLang = languages.find((l) => l.code === active);
  const list = byLang[active] || [];

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Course library</h1>
          <p className="muted">Leveled courses aligned to CEFR, JLPT, TOPIK and HSK. Pick a language to begin.</p>
        </div>
      </div>

      {toast ? <div className="toast">{toast}</div> : null}

      <div className="lang-tabs">
        {languages.map((l) => (
          <button key={l.code} className={`lang-tab${active === l.code ? " active" : ""}`} onClick={() => setActive(l.code)}>
            <span className="lang-flag">{l.flag}</span>
            <span className="lang-name">{l.name}</span>
            {enrolledLangIds.has(l.id) ? <span className="enrolled-dot" title="Enrolled" /> : null}
          </button>
        ))}
      </div>

      {activeLang ? (
        <div className="lang-banner" style={{ borderColor: "#e5e7eb" }}>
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

      <div className="course-grid">
        {list.map((c) => (
          <CourseCard key={c.id} course={c} enrolled={enrolledLangIds.has(c.language.id)} />
        ))}
      </div>
    </div>
  );
}
