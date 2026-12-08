import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../store";
import { LevelRing, ProgressBar, SkillBar, Spinner, EmptyState } from "../components/ui";

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [dash, setDash] = useState(null);
  const [rec, setRec] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.dashboard(), api.recommendations()])
      .then(([d, r]) => { setDash(d); setRec(r); })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading your dashboard…" />;
  if (!dash) return <EmptyState title="Could not load dashboard" />;

  const weeklyMax = Math.max(10, ...dash.weekly_xp.map((w) => w.xp));

  return (
    <div className="page">
      <section className="hero-card">
        <div className="hero-left">
          <LevelRing level={dash.level} />
          <div>
            <h1>Welcome back, {user?.display_name || user?.username} 👋</h1>
            <p className="muted">
              {dash.level_title} · Level {dash.level} · {dash.total_xp} XP
            </p>
            <div className="row gap10" style={{ marginTop: 8 }}>
              <span className="pill hot">🔥 {dash.streak}-day streak</span>
              <span className="pill cool">🎯 {dash.xp_to_next} XP to next level</span>
            </div>
          </div>
        </div>
        <div className="hero-stats">
          <Stat label="Lessons" value={dash.lessons_completed} icon="📘" />
          <Stat label="Accuracy" value={`${dash.accuracy}%`} icon="🎯" />
          <Stat label="Study time" value={`${dash.study_minutes}m`} icon="⏱" />
          <Stat label="Languages" value={dash.courses_enrolled} icon="🌍" />
        </div>
      </section>

      <div className="cols">
        <section className="col-main">
          <div className="panel">
            <div className="panel-head">
              <h2>✨ Your personal learning path</h2>
              {rec?.focus_skill ? <span className="pill warn">Focus: {rec.focus_skill}</span> : null}
            </div>
            {rec ? (
              <>
                <p className="muted" style={{ marginTop: -4 }}>{rec.message}</p>
                <div className="rec-list">
                  {rec.recommended.map((r) => (
                    <div key={r.lesson.id} className="rec-item" onClick={() => navigate(`/lessons/${r.lesson.id}`)}>
                      <span className="rec-emoji">{r.course.emoji}</span>
                      <div className="rec-main">
                        <div className="row gap8">
                          <span className="level-tag" style={{ background: r.course.color }}>{r.course.level}</span>
                          <strong>{r.lesson.title}</strong>
                        </div>
                        <p className="muted small">{r.course.language.flag} {r.course.title}</p>
                        <span className="reason">{r.reason}</span>
                      </div>
                      <span className="go-arrow">→</span>
                    </div>
                  ))}
                  {!rec.recommended.length ? <EmptyState icon="🎉" title="All caught up!" hint="You've completed everything available." /> : null}
                </div>
              </>
            ) : null}
          </div>

          <div className="panel">
            <h2>📅 This week</h2>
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
            <h2>🕘 Recent activity</h2>
            {dash.recent_activity.length ? (
              <ul className="activity">
                {dash.recent_activity.map((a, i) => (
                  <li key={i}>
                    <span className={`dot ${a.correct ? "ok" : "no"}`} />
                    <span className="act-prompt">{a.prompt || a.kind}</span>
                    <span className="muted small">{a.lesson}</span>
                    <span className={`pill ${a.correct ? "ok" : "no"}`}>{a.correct ? "correct" : "missed"}</span>
                  </li>
                ))}
              </ul>
            ) : <EmptyState icon="🌱" title="No activity yet" hint="Start a lesson to see your history here." />}
          </div>
        </section>

        <aside className="col-side">
          <div className="panel">
            <h2>🧠 Skills</h2>
            {dash.skill_stats.length ? (
              <div className="stack">
                {dash.skill_stats.map((s) => <SkillBar key={s.skill} skill={s.skill} accuracy={s.accuracy} attempts={s.attempts} />)}
              </div>
            ) : <p className="muted">Complete some activities to see your skill breakdown.</p>}
          </div>

          <div className="panel">
            <h2>🎯 Daily goal</h2>
            <p className="muted small">Aim for 15 focused minutes a day to keep your streak alive.</p>
            <ProgressBar value={Math.min(100, (dash.study_minutes % 30) * 3.3)} color="#10b981" height={10} />
            <div className="row between small muted" style={{ marginTop: 6 }}>
              <span>{dash.study_minutes} min studied</span><span>Goal 15 min/day</span>
            </div>
          </div>

          {rec?.suggested_language ? (
            <div className="panel accent">
              <h2>🌍 Try something new</h2>
              <p className="muted small">
                Curious about <strong>{rec.suggested_language.name}</strong> ({rec.suggested_language.native_name})?
                {" "}{rec.suggested_language.description}
              </p>
              <button className="primary-btn" onClick={() => navigate("/courses")}>Explore courses</button>
            </div>
          ) : null}
        </aside>
      </div>
    </div>
  );
}

function Stat({ label, value, icon }) {
  return (
    <div className="stat">
      <span className="stat-ico">{icon}</span>
      <span className="stat-val">{value}</span>
      <span className="stat-label">{label}</span>
    </div>
  );
}
