import { useNavigate } from "react-router-dom";
import { clampPercent } from "../lib/format";

export function Spinner({ label }) {
  return (
    <div className="center-screen">
      <div className="spinner" />
      {label ? <p className="muted">{label}</p> : null}
    </div>
  );
}

export function Skeleton({ lines = 3, height = 14 }) {
  return (
    <div className="skeleton-stack" aria-hidden="true">
      {Array.from({ length: lines }).map((_, index) => (
        <div
          key={index}
          className="skeleton"
          style={{ height, width: `${100 - (index % 3) * 12}%` }}
        />
      ))}
    </div>
  );
}

export function ProgressBar({ value = 0, color = "#6366f1", height = 8, label }) {
  const pct = clampPercent(value);
  return (
    <div
      className="pbar"
      style={{ height }}
      role="progressbar"
      aria-valuenow={pct}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label}
    >
      <div className="pbar-fill" style={{ width: `${pct}%`, background: color }} />
    </div>
  );
}

const SKILL_META = {
  vocab: { label: "Vocabulary", icon: "🔤", color: "#8b5cf6" },
  grammar: { label: "Grammar", icon: "✍️", color: "#0ea5e9" },
  listening: { label: "Listening", icon: "🎧", color: "#f59e0b" },
  shadowing: { label: "Speaking", icon: "🎤", color: "#10b981" },
};

export function skillMeta(skill) {
  return SKILL_META[skill] || { label: skill, icon: "•", color: "#6366f1" };
}

export function SkillBar({ skill, accuracy, attempts }) {
  const meta = skillMeta(skill);
  return (
    <div className="skillbar">
      <div className="skillbar-top">
        <span>{meta.icon} {meta.label}</span>
        <span className="muted">{accuracy}%{attempts != null ? ` · ${attempts} tries` : ""}</span>
      </div>
      <ProgressBar value={accuracy} color={meta.color} label={`${meta.label} accuracy`} />
    </div>
  );
}

export function LevelRing({ level, size = 72, percent }) {
  return (
    <div
      className="level-ring"
      style={{ width: size, height: size }}
      title={percent != null ? `${percent}% to level ${level + 1}` : undefined}
    >
      <span className="level-num">{level}</span>
      {percent != null ? (
        <span className="level-sub">{clampPercent(percent)}%</span>
      ) : null}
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
            <ProgressBar value={course.progress_percent} color={course.color} label={`${course.title} progress`} />
            <div className="row between small muted" style={{ marginTop: 6 }}>
              <span>{course.completed_lessons}/{course.lesson_count} done</span>
              <span>{course.progress_percent}%</span>
            </div>
          </>
        ) : (
          <div className="row between" style={{ marginTop: 8 }}>
            <span className="muted small">{course.language.name}</span>
            {onEnroll ? (
              <button
                className="ghost-btn small"
                onClick={(event) => {
                  event.stopPropagation();
                  onEnroll(course);
                }}
              >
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
  const meta = skillMeta(lesson.skill);
  return (
    <div className="lesson-row" onClick={() => onOpen(lesson)}>
      <div className={`lesson-index ${stateMeta.cls}`}>{lesson.status === "completed" ? "✓" : index}</div>
      <div className="lesson-main">
        <h4>{lesson.title}</h4>
        <p className="muted small">{lesson.description}</p>
        <div className="row gap8 small muted" style={{ marginTop: 4 }}>
          <span>{meta.icon} {meta.label}</span>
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
      <div className="popup-card" onClick={(event) => event.stopPropagation()} role="dialog" aria-label="Achievement unlocked">
        <h2>🎉 Achievement unlocked!</h2>
        {achievements.map((achievement) => (
          <div key={achievement.id} className="achievement-unlock">
            <span className="ach-icon big">{achievement.icon}</span>
            <div>
              <strong>{achievement.title}</strong>
              <p className="muted small">{achievement.description}</p>
              <span className="xp-badge">+{achievement.xp_reward} XP</span>
            </div>
          </div>
        ))}
        <button className="primary-btn" onClick={onClose}>Continue</button>
      </div>
    </div>
  );
}

export function EmptyState({ icon = "🌱", title, hint, action }) {
  return (
    <div className="empty">
      <span className="empty-icon">{icon}</span>
      <h3>{title}</h3>
      {hint ? <p className="muted">{hint}</p> : null}
      {action}
    </div>
  );
}
