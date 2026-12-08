import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { AchievementPopup, ProgressBar, Spinner, EmptyState } from "../components/ui";
import { createRecognizer, recognitionSupported, similarity, speak, stopSpeaking } from "../speech";

const KIND_META = {
  vocab: { label: "Vocabulary", icon: "🔤", color: "#8b5cf6" },
  grammar: { label: "Grammar", icon: "✍️", color: "#0ea5e9" },
  listening: { label: "Listening", icon: "🎧", color: "#f59e0b" },
  shadowing: { label: "Speaking", icon: "🎤", color: "#10b981" },
};

export default function Lesson() {
  const { lessonId } = useParams();
  const navigate = useNavigate();
  const [lesson, setLesson] = useState(null);
  const [loading, setLoading] = useState(true);
  const [idx, setIdx] = useState(0);
  const [done, setDone] = useState(false);
  const [finish, setFinish] = useState(null);
  const [awarded, setAwarded] = useState([]);
  const [showPopup, setShowPopup] = useState(false);
  const correctRef = useRef(0);

  useEffect(() => {
    // Reset all player state whenever the lesson changes.
    setLesson(null);
    setLoading(true);
    setIdx(0);
    setDone(false);
    setFinish(null);
    setAwarded([]);
    setShowPopup(false);
    correctRef.current = 0;
    api.lesson(lessonId).then(setLesson).catch(() => {}).finally(() => setLoading(false));
    return () => stopSpeaking();
  }, [lessonId]);

  if (loading) return <Spinner />;
  if (!lesson) return <EmptyState title="Lesson not found" />;

  const locale = lesson.course?.language?.tts_locale || "en-US";
  const items = lesson.items || [];
  const item = items[idx];

  async function handleResult(correct) {
    if (correct) correctRef.current += 1;
    try {
      const res = await api.attempt({ item_id: item.id, user_answer: "", correct, score: 0 });
      if (res?.new_achievements?.length) setAwarded((a) => [...a, ...res.new_achievements]);
    } catch { /* ignore attempt errors, keep flow */ }
    if (idx + 1 < items.length) {
      setIdx(idx + 1);
    } else {
      await finishLesson();
    }
  }

  async function finishLesson() {
    const score = Math.round((correctRef.current / Math.max(1, items.length)) * 100);
    try {
      const res = await api.completeLesson(lesson.id, score);
      if (res?.new_achievements?.length) setAwarded((a) => [...a, ...res.new_achievements]);
      setFinish(res);
    } catch {
      setFinish({ score, xp_gained: 0, next_lesson_id: null });
    }
    setDone(true);
    setShowPopup(true);
  }

  if (!items.length) return <EmptyState icon="📭" title="This lesson has no activities yet" />;

  return (
    <div className="lesson-page">
      <div className="lesson-topbar">
        <button className="ghost-btn small" onClick={() => navigate(`/courses/${lesson.course_id}`)}>← Exit</button>
        <div className="lesson-title-block">
          <strong>{lesson.title}</strong>
          <span className="muted small">{lesson.course?.language?.flag} {lesson.course?.title}</span>
        </div>
        {!done ? <span className="muted small">{idx + 1}/{items.length}</span> : <span />}
      </div>

      {!done ? (
        <>
          <ProgressBar value={(idx / items.length) * 100} color={KIND_META[item.kind]?.color || "#6366f1"} height={6} />
          <div className="lesson-stage">
            <ModuleSwitch key={item.id} item={item} locale={locale} onResult={handleResult} />
          </div>
        </>
      ) : (
        <Summary finish={finish} lesson={lesson} correct={correctRef.current} total={items.length} onClosePopup={() => setShowPopup(false)}
                 onNext={() => { stopSpeaking(); if (finish?.next_lesson_id) navigate(`/lessons/${finish.next_lesson_id}`); else navigate(`/courses/${lesson.course_id}`); }} />
      )}

      {showPopup ? <AchievementPopup achievements={awarded} onClose={() => setShowPopup(false)} /> : null}
    </div>
  );
}

function ModuleSwitch({ item, locale, onResult }) {
  const meta = KIND_META[item.kind] || { label: item.kind, icon: "•", color: "#6366f1" };
  return (
    <div className="module-card">
      <div className="module-head">
        <span className="module-badge" style={{ background: meta.color }}>{meta.icon} {meta.label}</span>
        <span className="muted small">+{item.points} XP</span>
      </div>
      {item.kind === "vocab" && <VocabModule item={item} locale={locale} onResult={onResult} />}
      {item.kind === "grammar" && <GrammarModule item={item} onResult={onResult} />}
      {item.kind === "listening" && <ListeningModule item={item} locale={locale} onResult={onResult} />}
      {item.kind === "shadowing" && <ShadowingModule item={item} locale={locale} onResult={onResult} />}
    </div>
  );
}

// ---------------- Vocabulary (flashcard) ----------------
function VocabModule({ item, locale, onResult }) {
  const p = item.payload || {};
  const [revealed, setRevealed] = useState(false);
  return (
    <div className="vocab">
      <div className="flashcard" onClick={() => setRevealed(true)}>
        <div className="fc-word">{p.word || item.prompt}</div>
        {p.reading ? <div className="fc-reading">{p.reading}</div> : null}
        {p.romaji ? <div className="fc-romaji">{p.romaji}</div> : null}
        <button className="ghost-btn small" onClick={(e) => { e.stopPropagation(); speak(p.word || item.prompt, locale); }}>
          🔊 Hear it
        </button>
      </div>
      {!revealed ? (
        <button className="primary-btn" onClick={() => setRevealed(true)}>Show meaning</button>
      ) : (
        <div className="fc-back">
          <div className="fc-meaning">{p.meaning || item.answer}</div>
          {p.pos ? <span className="pill">{p.pos}</span> : null}
          {p.example ? (
            <div className="example">
              <div className="row between">
                <strong>{p.example}</strong>
                <button className="icon-btn" onClick={() => speak(p.example, locale)}>🔊</button>
              </div>
              <p className="muted small">{p.example_translation}</p>
            </div>
          ) : null}
          <div className="row gap10" style={{ marginTop: 12 }}>
            <button className="ghost-btn grow" onClick={() => onResult(false)}>🔁 Review again</button>
            <button className="primary-btn grow" onClick={() => onResult(true)}>✓ I knew it</button>
          </div>
        </div>
      )}
    </div>
  );
}

// ---------------- Grammar (multiple choice) ----------------
function GrammarModule({ item, onResult }) {
  const p = item.payload || {};
  const options = p.options || [];
  const [choice, setChoice] = useState(null);
  const [checked, setChecked] = useState(false);
  const correct = checked && choice === p.correct_index;
  return (
    <div className="quiz">
      <h3 className="quiz-q">{p.question || item.prompt}</h3>
      {p.sentence ? (
        <div className="sentence-box">
          <div>{p.sentence}</div>
          {p.translation ? <div className="muted small">{p.translation}</div> : null}
        </div>
      ) : null}
      <div className="options">
        {options.map((opt, i) => {
          let cls = "option";
          if (checked) {
            if (i === p.correct_index) cls += " correct";
            else if (i === choice) cls += " wrong";
          } else if (i === choice) cls += " selected";
          return (
            <button key={i} className={cls} disabled={checked} onClick={() => setChoice(i)}>
              <span className="opt-key">{String.fromCharCode(65 + i)}</span>{opt}
            </button>
          );
        })}
      </div>
      {checked ? <Feedback correct={correct} text={item.explanation} /> : null}
      {!checked ? (
        <button className="primary-btn full" disabled={choice === null} onClick={() => setChecked(true)}>Check</button>
      ) : (
        <button className="primary-btn full" onClick={() => onResult(correct)}>Continue →</button>
      )}
    </div>
  );
}

// ---------------- Listening ----------------
function ListeningModule({ item, locale, onResult }) {
  const p = item.payload || {};
  const options = p.options || [];
  const [choice, setChoice] = useState(null);
  const [checked, setChecked] = useState(false);
  const [progress, setProgress] = useState(0);
  const correct = checked && choice === p.correct_index;

  useEffect(() => {
    const t = setInterval(() => setProgress((v) => Math.min(100, v + 3)), 90);
    return () => clearInterval(t);
  }, []);

  function play(rate = 1) {
    setProgress(0);
    speak(p.audio_text || p.transcript, locale, rate);
  }

  return (
    <div className="quiz">
      <h3 className="quiz-q">🎧 Listen and choose the correct meaning</h3>
      <div className="audio-player">
        <button className="play-btn" onClick={() => play(1)}>▶ Play</button>
        <button className="ghost-btn small" onClick={() => play(0.7)}>🐢 Slow</button>
        <div className="audio-wave">
          {Array.from({ length: 28 }).map((_, i) => (
            <span key={i} className={`wave-bar${progress > (i / 28) * 100 ? " active" : ""}`} style={{ height: `${20 + (i % 5) * 12}%` }} />
          ))}
        </div>
      </div>
      <div className="options">
        {options.map((opt, i) => {
          let cls = "option";
          if (checked) {
            if (i === p.correct_index) cls += " correct";
            else if (i === choice) cls += " wrong";
          } else if (i === choice) cls += " selected";
          return (
            <button key={i} className={cls} disabled={checked} onClick={() => setChoice(i)}>
              <span className="opt-key">{String.fromCharCode(65 + i)}</span>{opt}
            </button>
          );
        })}
      </div>
      {checked ? (
        <div className="reveal-box">
          <div className="row between">
            <strong>{p.transcript}</strong>
            <button className="icon-btn" onClick={() => speak(p.audio_text || p.transcript, locale)}>🔊</button>
          </div>
          {p.reading ? <div className="muted small">{p.reading}</div> : null}
          <p className="muted">{p.translation}</p>
        </div>
      ) : null}
      {!checked ? (
        <button className="primary-btn full" disabled={choice === null} onClick={() => setChecked(true)}>Check</button>
      ) : (
        <button className="primary-btn full" onClick={() => onResult(correct)}>Continue →</button>
      )}
    </div>
  );
}

// ---------------- Shadowing ----------------
function ShadowingModule({ item, locale, onResult }) {
  const p = item.payload || {};
  const [recognizing, setRecognizing] = useState(false);
  const [heard, setHeard] = useState("");
  const [score, setScore] = useState(null);
  const [showTranslation, setShowTranslation] = useState(false);
  const recRef = useRef(null);
  const supported = recognitionSupported();

  function startRec() {
    if (!supported) return;
    const rec = createRecognizer(locale);
    if (!rec) return;
    recRef.current = rec;
    setHeard("");
    setScore(null);
    setRecognizing(true);
    rec.onresult = (e) => {
      const transcript = e.results[0][0].transcript;
      setHeard(transcript);
      setScore(similarity(p.text || item.answer, transcript));
    };
    rec.onerror = () => setRecognizing(false);
    rec.onend = () => setRecognizing(false);
    rec.start();
  }

  const correct = score === null ? true : score >= 0.6;

  return (
    <div className="shadow">
      <h3 className="quiz-q">🎤 Listen, then repeat aloud</h3>
      <div className="shadow-target">
        <div className="shadow-text">{p.text || item.answer}</div>
        {p.reading ? <div className="muted small">{p.reading}</div> : null}
        {p.romaji ? <div className="fc-romaji">{p.romaji}</div> : null}
        <div className="row gap10" style={{ marginTop: 10 }}>
          <button className="ghost-btn small" onClick={() => speak(p.audio_text || p.text, locale)}>▶ Play</button>
          <button className="ghost-btn small" onClick={() => speak(p.audio_text || p.text, locale, 0.7)}>🐢 Slow</button>
          <button className="ghost-btn small" onClick={() => setShowTranslation((s) => !s)}>
            {showTranslation ? "Hide" : "Show"} meaning
          </button>
        </div>
        {showTranslation ? <p className="muted" style={{ marginTop: 8 }}>{p.translation}</p> : null}
      </div>

      <div className="shadow-record">
        {supported ? (
          <>
            <button className={`record-btn${recognizing ? " recording" : ""}`} onClick={startRec} disabled={recognizing}>
              {recognizing ? "● Listening…" : "🎙 Record & compare"}
            </button>
            {heard ? (
              <div className="heard-box">
                <div className="muted small">We heard:</div>
                <div>“{heard}”</div>
                {score !== null ? (
                  <div className={`score-tag ${correct ? "ok" : "warn"}`}>
                    Match: {Math.round(score * 100)}% {correct ? "great!" : "try again"}
                  </div>
                ) : null}
              </div>
            ) : null}
          </>
        ) : (
          <p className="muted small">Speech recognition isn't available in this browser — repeat aloud, then continue.</p>
        )}
      </div>

      {p.tip ? <p className="tip">💡 {p.tip}</p> : null}
      <button className="primary-btn full" onClick={() => onResult(correct)}>
        {score === null ? "I practised it →" : "Continue →"}
      </button>
    </div>
  );
}

function Feedback({ correct, text }) {
  return (
    <div className={`feedback ${correct ? "ok" : "no"}`}>
      <strong>{correct ? "✅ Correct!" : "❌ Not quite"}</strong>
      {text ? <p>{text}</p> : null}
    </div>
  );
}

function Summary({ finish, lesson, correct, total, onNext, onClosePopup }) {
  const score = finish?.score ?? Math.round((correct / Math.max(1, total)) * 100);
  return (
    <div className="lesson-stage">
      <div className="module-card summary">
        <span className="summary-emoji">{score >= 80 ? "🌟" : score >= 50 ? "👏" : "💪"}</span>
        <h1>Lesson complete!</h1>
        <p className="muted">{lesson.title}</p>
        <div className="summary-stats">
          <div><span className="sum-val">{score}%</span><span className="muted small">Score</span></div>
          <div><span className="sum-val">{correct}/{total}</span><span className="muted small">Correct</span></div>
          <div><span className="sum-val">+{finish?.xp_gained ?? 0}</span><span className="muted small">XP earned</span></div>
        </div>
        <div className="row gap10 center-row">
          <button className="ghost-btn" onClick={onClosePopup}>Close</button>
          <button className="primary-btn" onClick={onNext}>
            {finish?.next_lesson_id ? "Next lesson →" : "Back to course"}
          </button>
        </div>
      </div>
    </div>
  );
}
