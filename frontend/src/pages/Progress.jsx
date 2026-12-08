import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { LevelRing, ProgressBar, SkillBar, Spinner, EmptyState } from "../components/ui";

export default function Progress() {
  const navigate = useNavigate();
  const [dash, setDash] = useState(null);
  const [courses, setCourses] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.dashboard(), api.courseProgress()])
      .then(([d, c]) => { setDash(d); setCourses(c); })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Crunching your stats…" />;
  if (!dash) return <EmptyState title="No data" />;

  const weeklyMax = Math.max(10, ...dash.weekly_xp.map((w) => w.xp));

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Learning progress</h1>
          <p className="muted">Track your accuracy, streaks and course completion.</p>
        </div>
      </div>

      <div className="stat-row">
        <StatCard icon="⭐" value={dash.total_xp} label="Total XP" />
        <StatCard icon="🔥" value={dash.streak} label="Day streak" />
        <StatCard icon="📘" value={dash.lessons_completed} label="Lessons done" />
        <StatCard icon="🎯" value={`${dash.accuracy}%`} label="Accuracy" />
      </div>

      <div className="cols">
        <section className="col-main">
          <div className="panel">
            <h2>📈 XP this week</h2>
            <div className="week-chart">
              {dash.weekly_xp.map((w) => (
                <div key={w.date} className="week-col">
                  <div className="week-bar-wrap">
                    <div className="week-bar" style={{ height: `${Math.round((w.xp / weeklyMax) * 100)}%` }} title={`${w.xp} XP`} />
                  </div>
                  <span className="week-label">{new Date(w.date).toLocaleDateString("en", { weekday: "short" })}</span>
                  <span className="week-xp">{w.xp}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="panel">
            <h2>📚 Course progress</h2>
            {courses.length ? (
              <div className="stack">
                {courses.map((cp) => (
                  <div key={cp.course.id} className="course-progress-row" onClick={() => navigate(`/courses/${cp.course.id}`)}>
                    <span className="cp-emoji">{cp.course.emoji}</span>
                    <div className="cp-main">
                      <div className="row between">
                        <strong>{cp.course.title}</strong>
                        <span className="muted small">{cp.completed_lessons}/{cp.total_lessons} · avg {cp.avg_score}%</span>
                      </div>
                      <ProgressBar value={cp.progress_percent} color={cp.course.color} />
                    </div>
                  </div>
                ))}
              </div>
            ) : <EmptyState icon="📚" title="No courses yet" hint="Enroll in a language to start tracking progress." />}
          </div>
        </section>

        <aside className="col-side">
          <div className="panel">
            <h2>🧠 Skill breakdown</h2>
            <div className="stack">
              {dash.skill_stats.length
                ? dash.skill_stats.map((s) => <SkillBar key={s.skill} skill={s.skill} accuracy={s.accuracy} attempts={s.attempts} />)
                : <p className="muted">No activity yet.</p>}
            </div>
          </div>
          <div className="panel center-panel">
            <LevelRing level={dash.level} size={92} />
            <h3>{dash.level_title}</h3>
            <p className="muted small">{dash.xp_to_next} XP to level {dash.level + 1}</p>
            <ProgressBar value={((dash.total_xp % 100) / 100) * 100} color="#6366f1" />
          </div>
        </aside>
      </div>
    </div>
  );
}

function StatCard({ icon, value, label }) {
  return (
    <div className="stat-card">
      <span className="stat-ico">{icon}</span>
      <div><div className="stat-val">{value}</div><div className="muted small">{label}</div></div>
    </div>
  );
}
