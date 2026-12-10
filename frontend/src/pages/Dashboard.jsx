import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../store";
import { EmptyState, LevelRing, ProgressBar, Skeleton, SkillBar, skillMeta } from "../components/ui";
import { clampPercent, goalProgress, weekday } from "../lib/format";

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [dash, setDash] = useState(null);
  const [rec, setRec] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api.dashboard(), api.recommendations()])
      .then(([dashboard, recommendations]) => {
        setDash(dashboard);
        setRec(recommendations);
      })
      .catch((cause) => setError(cause.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="page">
        <div className="panel"><Skeleton lines={4} height={18} /></div>
        <div className="cols">
          <div className="panel"><Skeleton lines={5} /></div>
          <div className="panel"><Skeleton lines={3} /></div>
        </div>
      </div>
    );
  }
  if (error) return <EmptyState icon="⚠️" title="Could not load dashboard" hint={error} />;
  if (!dash) return <EmptyState title="Could not load dashboard" />;

  const weeklyMax = Math.max(10, ...dash.weekly_xp.map((day) => day.xp));
  const goalPct = goalProgress(dash.today_xp, dash.daily_goal_xp);

  return (
    <div className="page">
      <section className="hero-card">
        <div className="hero-left">
          <LevelRing level={dash.level} percent={dash.level_progress} />
          <div>
            <h1>Welcome back, {user?.display_name || user?.username} 👋</h1>
            <p className="muted">
              {dash.level_title} · Level {dash.level} · {dash.total_xp} XP
            </p>
            <div className="row gap10 wrap" style={{ marginTop: 8 }}>
              <span className="pill hot">🔥 {dash.streak}-day streak</span>
              {dash.best_streak > dash.streak ? <span className="pill">🏅 Best {dash.best_streak}</span> : null}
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
          {dash.review.due > 0 ? (
            <div className="panel review-callout">
              <div>
                <h2>🔁 {dash.review.due} due for review</h2>
                <p className="muted small">
                  {dash.review.total} items in rotation · {dash.review.mastered} mastered. A short session now
                  protects what you already learned.
                </p>
              </div>
              <button className="primary-btn" onClick={() => navigate("/review")}>Start review</button>
            </div>
          ) : null}

          <div className="panel">
            <div className="panel-head">
              <h2>✨ Your personal learning path</h2>
              {rec?.focus_skill ? (
                <span className="pill warn">{skillMeta(rec.focus_skill).icon} Focus: {skillMeta(rec.focus_skill).label}</span>
              ) : null}
            </div>
            {rec ? (
              <>
                <p className="muted" style={{ marginTop: -4 }}>{rec.message}</p>
                <div className="rec-list">
                  {rec.recommended.map((entry) => (
                    <div
                      key={entry.lesson.id}
                      className="rec-item"
                      role="button"
                      tabIndex={0}
                      onClick={() => navigate(`/lessons/${entry.lesson.id}`)}
                      onKeyDown={(event) => { if (event.key === "Enter") navigate(`/lessons/${entry.lesson.id}`); }}
                    >
                      <span className="rec-emoji">{entry.course.emoji}</span>
                      <div className="rec-main">
                        <div className="row gap8">
                          <span className="level-tag" style={{ background: entry.course.color }}>{entry.course.level}</span>
                          <strong>{entry.lesson.title}</strong>
                        </div>
                        <p className="muted small">{entry.course.language.flag} {entry.course.title}</p>
                        <span className="reason">{entry.reason}</span>
                      </div>
                      <span className="go-arrow">→</span>
                    </div>
                  ))}
                  {!rec.recommended.length ? (
                    <EmptyState icon="🎉" title="All caught up!" hint="You've completed everything available." />
                  ) : null}
                </div>
              </>
            ) : null}
          </div>

          <div className="panel">
            <h2>📅 This week</h2>
            <div className="week-chart">
              {dash.weekly_xp.map((day) => (
                <div key={day.date} className="week-col">
                  <div className="week-bar-wrap">
                    <div
                      className={`week-bar${day.date === dash.weekly_xp[dash.weekly_xp.length - 1].date ? " today" : ""}`}
                      style={{ height: `${Math.round((day.xp / weeklyMax) * 100)}%` }}
                      title={`${day.xp} XP`}
                    />
                  </div>
                  <span className="week-label">{weekday(day.date)}</span>
                  <span className="week-xp">{day.xp}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="panel">
            <h2>🕘 Recent activity</h2>
            {dash.recent_activity.length ? (
              <ul className="activity">
                {dash.recent_activity.map((entry, index) => (
                  <li key={index}>
                    <span className={`dot ${entry.correct ? "ok" : "no"}`} />
                    <span className="act-prompt">{entry.prompt || entry.kind}</span>
                    <span className="muted small">{entry.lesson}</span>
                    <span className={`pill ${entry.correct ? "ok" : "no"}`}>{entry.correct ? "correct" : "missed"}</span>
                  </li>
                ))}
              </ul>
            ) : <EmptyState icon="🌱" title="No activity yet" hint="Start a lesson to see your history here." />}
          </div>
        </section>

        <aside className="col-side">
          <div className="panel">
            <h2>🎯 Today's goal</h2>
            <p className="muted small">
              {dash.today_xp} of ~{dash.daily_goal_xp} XP · {dash.daily_goal_minutes} min target
              {dash.today_lessons ? ` · ${dash.today_lessons} lesson${dash.today_lessons === 1 ? "" : "s"} finished` : ""}
            </p>
            <ProgressBar value={goalPct} color={goalPct >= 100 ? "#10b981" : "#6366f1"} height={10} label="Daily XP goal" />
            <div className="row between small muted" style={{ marginTop: 6 }}>
              <span>{clampPercent(goalPct)}%</span>
              <span>{goalPct >= 100 ? "Goal reached 🎉" : `${Math.max(0, dash.daily_goal_xp - dash.today_xp)} XP to go`}</span>
            </div>
          </div>

          <div className="panel">
            <h2>🧠 Skills</h2>
            {dash.skill_stats.length ? (
              <div className="stack">
                {dash.skill_stats.map((stat) => (
                  <SkillBar key={stat.skill} skill={stat.skill} accuracy={stat.accuracy} attempts={stat.attempts} />
                ))}
              </div>
            ) : <p className="muted">Complete some activities to see your skill breakdown.</p>}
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
