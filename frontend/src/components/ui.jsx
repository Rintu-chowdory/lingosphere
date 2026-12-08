import { useNavigate } from "react-router-dom";

export function Spinner({ label }) {
  return (
    <div className="center-screen">
      <div className="spinner" />
      {label ? <p className="muted">{label}</p> : null}
    </div>
  );
}

export function ProgressBar({ value = 0, color = "#6366f1", height = 8 }) {
  const pct = Math.max(0, Math.min(100, Math.round(value)));
  return (
    <div className="pbar" style={{ height }}>
      <div className="pbar-fill" style={{ width: `${pct}%`, background: color }} />
    </div>
  );
}

export function SkillBar({ skill, accuracy, attempts }) {
  const meta = {
    vocab: { label: "Vocabulary", icon: "🔤", color: "#8b5cf6" },
    grammar: { label: "Grammar", icon: "✍️", color: "#0ea5e9" },
    listening: { label: "Listening", icon: "🎧", color: "#f59e0b" },
    shadowing: { label: "Speaking", icon: "🎤", color: "#10b981" },
  }[skill] || { label: skill, icon: "•", color: "#6366f1" };
  return (
    <div className="skillbar">
      <div className="skillbar-top">
        <span>{meta.icon} {meta.label}</span>
        <span className="muted">{accuracy}%{attempts != null ? ` · ${attempts} tries` : ""}</span>
      </div>
      <ProgressBar value={accuracy} color={meta.color} />
    </div>
  );
}

export function LevelRing({ level, size = 72 }) {
  return (
    <div className="level-ring" style={{ width: size, height: size }}>
      <span className="level-num">{level}</span>
    </div>
  );
}

export function CourseCard({ course, onEnroll, enrolled }) {
  const navigate = useNavigate();
  return (
    <div className="card course-card" onClick={() => navigate(`/courses/${course.id}`)}>
      <div className="course-card-head" style={{ background: `linear-gradient(135deg, ${course.color}, ${course.color}bb)` }}>
        <span className="course-emoji">{course.emoji}</span>
        <span className="flag-pill">{course.language.flag}</span>
      </div>
      <div className="course-card-body">
        <div className="row between">
          <span className="level-tag">{course.level}</span>
          <span className="muted small">{course.lesson_count} lessons</span>
        </div>
        <h3 className="course-title">{course.title}</h3>
        <p className="muted small">{course.subtitle}</p>
        {enrolled ? (
          <>
            <ProgressBar value={course.progress_percent} color={course.color} />
            <div className="row between small muted" style={{ marginTop: 6 }}>
              <span>{course.completed_lessons}/{course.lesson_count} done</span>
              <span>{course.progress_percent}%</span>
            </div>
          </>
        ) : (
          <div className="row between" style={{ marginTop: 8 }}>
            <span className="muted small">{course.language.name}</span>
            {onEnroll ? (
              <button className="ghost-btn small" onClick={(e) => { e.stopPropagation(); onEnroll(course); }}>
                Enroll
              </button>
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}

export function LessonRow({ lesson, index, onOpen }) {
  const stateMeta = {
    completed: { label: "Completed", cls: "done" },
    in_progress: { label: "In progress", cls: "doing" },
    not_started: { label: "Not started", cls: "todo" },
  }[lesson.status] || { label: lesson.status, cls: "todo" };
  return (
    <div className="lesson-row" onClick={() => onOpen(lesson)}>
      <div className={`lesson-index ${stateMeta.cls}`}>{lesson.status === "completed" ? "✓" : index}</div>
      <div className="lesson-main">
        <h4>{lesson.title}</h4>
        <p className="muted small">{lesson.description}</p>
        <div className="row gap8 small muted" style={{ marginTop: 4 }}>
          <span>🎯 {lesson.xp_reward} XP</span>
          <span>⏱ {lesson.estimated_minutes} min</span>
          <span>🧩 {lesson.item_count} activities</span>
        </div>
      </div>
      <div className="lesson-side">
        <span className={`pill ${stateMeta.cls}`}>{stateMeta.label}</span>
        {lesson.status === "completed" ? <span className="muted small">{lesson.score}%</span> : null}
      </div>
    </div>
  );
}

export function AchievementPopup({ achievements, onClose }) {
  if (!achievements || !achievements.length) return null;
  return (
    <div className="popup-overlay" onClick={onClose}>
      <div className="popup-card" onClick={(e) => e.stopPropagation()}>
        <h2>🎉 Achievement unlocked!</h2>
        {achievements.map((a) => (
          <div key={a.id} className="achievement-unlock">
            <span className="ach-icon big">{a.icon}</span>
            <div>
              <strong>{a.title}</strong>
              <p className="muted small">{a.description}</p>
              <span className="xp-badge">+{a.xp_reward} XP</span>
            </div>
          </div>
        ))}
        <button className="primary-btn" onClick={onClose}>Continue</button>
      </div>
    </div>
  );
}

export function EmptyState({ icon = "🌱", title, hint }) {
  return (
    <div className="empty">
      <span className="empty-icon">{icon}</span>
      <h3>{title}</h3>
      {hint ? <p className="muted">{hint}</p> : null}
    </div>
  );
}
