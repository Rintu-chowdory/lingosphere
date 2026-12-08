import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { LessonRow, ProgressBar, Spinner, EmptyState } from "../components/ui";

export default function CourseDetail() {
  const { courseId } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.course(courseId).then(setData).catch(() => {}).finally(() => setLoading(false));
  }, [courseId]);

  if (loading) return <Spinner />;
  if (!data) return <EmptyState title="Course not found" />;

  const { course, lessons } = data;
  const nextLesson = lessons.find((l) => l.status !== "completed") || lessons[0];

  return (
    <div className="page">
      <button className="ghost-btn small" onClick={() => navigate("/courses")}>← Back to library</button>

      <section className="course-hero" style={{ background: `linear-gradient(135deg, ${course.color}, ${course.color}bb)` }}>
        <div className="course-hero-emoji">{course.emoji}</div>
        <div className="course-hero-info">
          <div className="row gap8">
            <span className="level-tag light">{course.level}</span>
            <span className="pill light">{course.language.flag} {course.language.name}</span>
          </div>
          <h1>{course.title}</h1>
          <p>{course.description}</p>
          <div className="course-hero-progress">
            <ProgressBar value={course.progress_percent} color="#ffffff" height={10} />
            <span className="small">{course.completed_lessons}/{course.lesson_count} lessons · {course.progress_percent}%</span>
          </div>
          {nextLesson ? (
            <button className="primary-btn light" onClick={() => navigate(`/lessons/${nextLesson.id}`)}>
              {course.completed_lessons ? "Continue course" : "Start course"} →
            </button>
          ) : null}
        </div>
      </section>

      <h2 className="section-title">Lessons</h2>
      <div className="lesson-list">
        {lessons.map((l, i) => (
          <LessonRow key={l.id} lesson={l} index={i + 1} onOpen={(lesson) => navigate(`/lessons/${lesson.id}`)} />
        ))}
      </div>
    </div>
  );
}
