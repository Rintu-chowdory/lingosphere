import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { EmptyState, LevelRing, ProgressBar, Skeleton, SkillBar, skillMeta } from "../components/ui";
import { weekday } from "../lib/format";

export default function Progress() {
  const navigate = useNavigate();
  const [dash, setDash] = useState(null);
  const [courses, setCourses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.dashboard(), api.courseProgress()])
      .then(([dashboard, courseRows]) => {
        setDash(dashboard);
        setCourses(courseRows);
      })
      .catch((cause) => setError(cause.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="page">
        <div className="panel"><Skeleton lines={3} height={18} /></div>
        <div className="panel"><Skeleton lines={5} /></div>
      </div>
    );
  }
  if (error) return <EmptyState icon="⚠️" title="Could not load progress" hint={error} />;
  if (!dash) return <EmptyState title="No data" />;

  const weeklyMax = Math.max(10, ...dash.weekly_xp.map((day) => day.xp));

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
        <StatCard icon="🔥" value={dash.streak} label={`Day streak · best ${dash.best_streak}`} />
        <StatCard icon="📘" value={dash.lessons_completed} label="Lessons done" />
        <StatCard icon="🎯" value={`${dash.accuracy}%`} label="Accuracy" />
      </div>

      <div className="cols">
        <section className="col-main">
          <div className="panel">
            <h2>📈 XP this week</h2>
            <div className="week-chart">
              {dash.weekly_xp.map((day) => (
                <div key={day.date} className="week-col">
                  <div className="week-bar-wrap">
                    <div className="week-bar" style={{ height: `${Math.round((day.xp / weeklyMax) * 100)}%` }} title={`${day.xp} XP`} />
                  </div>
                  <span className="week-label">{weekday(day.date)}</span>
                  <span className="week-xp">{day.xp}</span>
                </div>
              ))}
            </div>
            <p className="muted small" style={{ marginTop: 8 }}>
              Today: {dash.today_xp} XP · {dash.today_lessons} lesson{dash.today_lessons === 1 ? "" : "s"} completed
            </p>
          </div>

          <div className="panel">
            <h2>📚 Course progress</h2>
            {courses.length ? (
              <div className="stack">
                {courses.map((entry) => (
                  <div key={entry.course.id} className="course-progress-row" onClick={() => navigate(`/courses/${entry.course.id}`)}>
                    <span className="cp-emoji">{entry.course.emoji}</span>
                    <div className="cp-main">
                      <div className="row between">
                        <strong>{entry.course.title}</strong>
                        <span className="muted small">{entry.completed_lessons}/{entry.total_lessons} · avg {entry.avg_score}%</span>
                      </div>
                      <ProgressBar value={entry.progress_percent} color={entry.course.color} label={`${entry.course.title} progress`} />
                    </div>
                  </div>
                ))}
              </div>
            ) : <EmptyState icon="📚" title="No courses yet" hint="Enroll in a language to start tracking progress." />}
          </div>
        </section>

        <aside className="col-side">
          <div className="panel center-panel">
            <LevelRing level={dash.level} size={92} percent={dash.level_progress} />
            <h3>{dash.level_title}</h3>
            <p className="muted small">{dash.xp_to_next} XP to level {dash.level + 1}</p>
            <ProgressBar value={dash.level_progress} color="#6366f1" label="Level progress" />
          </div>

          <div className="panel">
            <h2>🔁 Review</h2>
            <div className="row between small">
              <span className="muted">Due now</span><strong>{dash.review.due}</strong>
            </div>
            <div className="row between small">
              <span className="muted">In rotation</span><strong>{dash.review.total}</strong>
            </div>
            <div className="row between small">
              <span className="muted">Mastered</span><strong>{dash.review.mastered}</strong>
            </div>
            <button className="ghost-btn full" style={{ marginTop: 10 }} onClick={() => navigate("/review")}>
              Open review queue
            </button>
          </div>

          <div className="panel">
            <h2>🧠 Skill breakdown</h2>
            <div className="stack">
              {dash.skill_stats.length
                ? dash.skill_stats.map((stat) => (
                    <SkillBar key={stat.skill} skill={stat.skill} accuracy={stat.accuracy} attempts={stat.attempts} />
                  ))
                : <p className="muted">No activity yet.</p>}
            </div>
            {dash.skill_stats.length ? (
              <p className="muted small" style={{ marginTop: 10 }}>
                Weakest area: {skillMeta([...dash.skill_stats].sort((a, b) => a.accuracy - b.accuracy)[0].skill).label}
              </p>
            ) : null}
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
