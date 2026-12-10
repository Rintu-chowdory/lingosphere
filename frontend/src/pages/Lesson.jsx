import { useCallback, useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { AchievementPopup, EmptyState, ProgressBar, Skeleton } from "../components/ui";
import { ModuleSwitch } from "../components/modules";
import { useToast } from "../components/Toast";
import { useAuth } from "../store";
import { skillMeta } from "../components/ui";
import { stopSpeaking } from "../speech";

export default function Lesson() {
  const { lessonId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();
  const { refreshReview, setUser } = useAuth();

  const [lesson, setLesson] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [index, setIndex] = useState(0);
  const [correctCount, setCorrectCount] = useState(0);
  const [xpEarned, setXpEarned] = useState(0);
  const [answered, setAnswered] = useState(0);
  const [finish, setFinish] = useState(null);
  const [awarded, setAwarded] = useState([]);
  const [showPopup, setShowPopup] = useState(false);
  const [busy, setBusy] = useState(false);
  const stageRef = useRef(null);

  useEffect(() => {
    let active = true;
    setLesson(null);
    setLoading(true);
    setLoadError("");
    setIndex(0);
    setCorrectCount(0);
    setXpEarned(0);
    setAnswered(0);
    setFinish(null);
    setAwarded([]);
    setShowPopup(false);

    api
      .lesson(lessonId)
      .then((data) => {
        if (active) setLesson(data);
      })
      .catch((error) => {
        if (active) setLoadError(error.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
      stopSpeaking();
    };
  }, [lessonId]);

  const items = lesson?.items || [];
  const item = items[index];
  const locale = lesson?.course?.language?.tts_locale || "en-US";

  const answerItem = useCallback(
    async (payload) => {
      if (!item) return null;
      const result = await api.attempt({ item_id: item.id, ...payload });
      setAnswered((value) => value + 1);
      if (result.correct) setCorrectCount((value) => value + 1);
      setXpEarned((value) => value + (result.xp_gained || 0));
      if (result.total_xp != null) setUser((current) => (current ? { ...current, xp: result.total_xp, streak: result.streak ?? current.streak } : current));
      if (result.new_achievements?.length) setAwarded((current) => [...current, ...result.new_achievements]);
      refreshReview();
      return result;
    },
    [item, refreshReview, setUser]
  );

  const finishLesson = useCallback(async () => {
    setBusy(true);
    const score = Math.round((correctCount / Math.max(1, items.length)) * 100);
    try {
      const result = await api.completeLesson(lesson.id, score);
      if (result.new_achievements?.length) setAwarded((current) => [...current, ...result.new_achievements]);
      setXpEarned((value) => value + (result.xp_gained || 0));
      if (result.total_xp != null) setUser((current) => (current ? { ...current, xp: result.total_xp } : current));
      setFinish(result);
    } catch (error) {
      toast.push(error.message, "error");
      setFinish({ score, xp_gained: 0, next_lesson_id: null });
    } finally {
      setBusy(false);
      setShowPopup(true);
      stageRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [correctCount, items.length, lesson, setUser, toast]);

  const goNext = useCallback(() => {
    stopSpeaking();
    if (index + 1 < items.length) {
      setIndex((value) => value + 1);
      stageRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    } else {
      finishLesson();
    }
  }, [finishLesson, index, items.length]);

  if (loading) {
    return (
      <div className="lesson-page">
        <Skeleton lines={2} height={18} />
        <div className="panel" style={{ marginTop: 16 }}>
          <Skeleton lines={5} height={16} />
        </div>
      </div>
    );
  }
  if (loadError) return <EmptyState icon="⚠️" title="Could not load this lesson" hint={loadError} />;
  if (!lesson) return <EmptyState title="Lesson not found" />;
  if (!items.length) return <EmptyState icon="📭" title="This lesson has no activities yet" />;

  const progress = (answered / items.length) * 100;

  return (
    <div className="lesson-page">
      <div className="lesson-topbar">
        <button className="ghost-btn small" onClick={() => navigate(`/courses/${lesson.course_id}`)}>← Exit</button>
        <div className="lesson-title-block">
          <strong>{lesson.title}</strong>
          <span className="muted small">
            {lesson.course?.language?.flag} {lesson.course?.title} · {skillMeta(lesson.skill).label}
          </span>
        </div>
        <div className="row gap10 small">
          {answered ? <span className="pill ok">+{xpEarned} XP</span> : null}
          <span className="muted">{Math.min(index + 1, items.length)}/{items.length}</span>
        </div>
      </div>

      {!finish ? (
        <>
          <ProgressBar value={progress} color={skillMeta(item.kind).color} height={6} label="Lesson progress" />
          <div className="lesson-stage" ref={stageRef}>
            <ModuleSwitch key={item.id} item={item} locale={locale} onAnswer={answerItem} onContinue={goNext} />
          </div>
        </>
      ) : (
        <div className="lesson-stage" ref={stageRef}>
          <Summary
            finish={finish}
            lesson={lesson}
            correct={correctCount}
            total={items.length}
            xpEarned={xpEarned}
            busy={busy}
            onReview={() => navigate("/review")}
            onNext={() => {
              stopSpeaking();
              if (finish?.next_lesson_id) navigate(`/lessons/${finish.next_lesson_id}`);
              else navigate(`/courses/${lesson.course_id}`);
            }}
          />
        </div>
      )}

      {showPopup ? <AchievementPopup achievements={awarded} onClose={() => setShowPopup(false)} /> : null}
    </div>
  );
}

function Summary({ finish, lesson, correct, total, xpEarned, busy, onNext, onReview }) {
  const score = finish?.score ?? Math.round((correct / Math.max(1, total)) * 100);
  const emoji = score >= 80 ? "🌟" : score >= 50 ? "👏" : "💪";
  return (
    <div className="module-card summary">
      <span className="summary-emoji">{emoji}</span>
      <h1>Lesson complete!</h1>
      <p className="muted">{lesson.title}</p>
      <div className="summary-stats">
        <div><span className="sum-val">{score}%</span><span className="muted small">Score</span></div>
        <div><span className="sum-val">{correct}/{total}</span><span className="muted small">Correct</span></div>
        <div><span className="sum-val">+{xpEarned}</span><span className="muted small">XP earned</span></div>
      </div>
      {finish?.first_completion === false ? (
        <p className="muted small">Practice run — replaying a lesson earns a small bonus.</p>
      ) : null}
      <div className="row gap10" style={{ marginTop: 16, justifyContent: "center" }}>
        <button className="ghost-btn" onClick={onReview}>🔁 Review these</button>
        <button className="primary-btn" onClick={onNext} disabled={busy}>
          {finish?.next_lesson_id ? "Next lesson →" : "Back to course →"}
        </button>
      </div>
    </div>
  );
}
