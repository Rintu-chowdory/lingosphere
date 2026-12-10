import { useCallback, useEffect, useRef, useState } from "react";
import { skillMeta } from "./ui";
import { createRecognizer, recognitionSupported, similarity, speak } from "../speech";

/**
 * Activity modules shared by the lesson player and the review queue.
 *
 * Every module reports the learner's raw answer through `onAnswer`, which is
 * expected to resolve with the server's grading result. The answer key is never
 * part of the payload, so correctness and explanations always come from the API.
 */

export function ModuleSwitch({ item, locale, onAnswer, onContinue }) {
  const meta = skillMeta(item.kind);
  return (
    <div className="module-card">
      <div className="module-head">
        <span className="module-badge" style={{ background: meta.color }}>{meta.icon} {meta.label}</span>
        <span className="muted small">+{item.points} XP</span>
      </div>
      {item.kind === "vocab" && <VocabModule item={item} locale={locale} onAnswer={onAnswer} onContinue={onContinue} />}
      {item.kind === "grammar" && <GrammarModule item={item} onAnswer={onAnswer} onContinue={onContinue} />}
      {item.kind === "listening" && <ListeningModule item={item} locale={locale} onAnswer={onAnswer} onContinue={onContinue} />}
      {item.kind === "shadowing" && <ShadowingModule item={item} locale={locale} onAnswer={onAnswer} onContinue={onContinue} />}
      {!["vocab", "grammar", "listening", "shadowing"].includes(item.kind) && (
        <p className="muted">Unsupported activity type: {item.kind}</p>
      )}
    </div>
  );
}

function useSubmit(onAnswer) {
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = useCallback(
    async (payload) => {
      if (busy || result) return;
      setBusy(true);
      setError("");
      try {
        const response = await onAnswer(payload);
        setResult(response || { correct: Boolean(payload.correct) });
      } catch (cause) {
        setError(cause.message || "Could not save your answer.");
      } finally {
        setBusy(false);
      }
    },
    [busy, onAnswer, result]
  );

  return { result, busy, error, submit };
}

function Feedback({ correct, text }) {
  return (
    <div className={`feedback ${correct ? "ok" : "no"}`} role="status">
      <strong>{correct ? "✅ Correct!" : "❌ Not quite"}</strong>
      {text ? <p>{text}</p> : null}
    </div>
  );
}

function ErrorLine({ error }) {
  return error ? <p className="error-line" role="alert">{error}</p> : null;
}

// ---------------- Vocabulary (flashcard) ----------------
function VocabModule({ item, locale, onAnswer, onContinue }) {
  const payload = item.payload || {};
  const [revealed, setRevealed] = useState(false);
  const { result, busy, error, submit } = useSubmit(onAnswer);

  useEffect(() => {
    function onKey(event) {
      if (event.target.tagName === "INPUT" || event.target.tagName === "TEXTAREA") return;
      if (event.code === "Space" || event.key === "Enter") {
        event.preventDefault();
        if (result) onContinue();
        else if (!revealed) setRevealed(true);
        else submit({ correct: true });
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [revealed, result, submit, onContinue]);

  return (
    <div className="vocab">
      <div className={`flashcard${revealed ? " revealed" : ""}`} onClick={() => setRevealed(true)}>
        <div className="fc-word">{payload.word || item.prompt}</div>
        {payload.reading ? <div className="fc-reading">{payload.reading}</div> : null}
        {payload.romaji ? <div className="fc-romaji">{payload.romaji}</div> : null}
        <button
          className="ghost-btn small"
          onClick={(event) => {
            event.stopPropagation();
            speak(payload.word || item.prompt, locale);
          }}
        >
          🔊 Hear it
        </button>
      </div>

      {!revealed ? (
        <button className="primary-btn" onClick={() => setRevealed(true)}>Show meaning <kbd>space</kbd></button>
      ) : (
        <div className="fc-back">
          <div className="fc-meaning">{payload.meaning || item.answer}</div>
          {payload.pos ? <span className="pill">{payload.pos}</span> : null}
          {payload.example ? (
            <div className="example">
              <div className="row between">
                <strong>{payload.example}</strong>
                <button className="icon-btn" onClick={() => speak(payload.example, locale)} aria-label="Play example">🔊</button>
              </div>
              <p className="muted small">{payload.example_translation}</p>
            </div>
          ) : null}

          <ErrorLine error={error} />

          {!result ? (
            <div className="row gap10" style={{ marginTop: 12 }}>
              <button className="ghost-btn grow" disabled={busy} onClick={() => submit({ correct: false })}>
                🔁 Review again
              </button>
              <button className="primary-btn grow" disabled={busy} onClick={() => submit({ correct: true })}>
                ✓ I knew it
              </button>
            </div>
          ) : (
            <>
              <Feedback correct={result.correct} text={result.review?.mastered ? "Card mastered — it comes back in a few days." : "Added to your review queue."} />
              <button className="primary-btn full" onClick={onContinue}>Continue → <kbd>enter</kbd></button>
            </>
          )}
        </div>
      )}
    </div>
  );
}

// ---------------- Grammar (multiple choice) ----------------
function GrammarModule({ item, onAnswer, onContinue }) {
  const payload = item.payload || {};
  const options = payload.options || [];
  const [choice, setChoice] = useState(null);
  const { result, busy, error, submit } = useSubmit(onAnswer);
  const correctIndex = result?.reveal?.correct_index;

  useEffect(() => {
    function onKey(event) {
      if (result) {
        if (event.key === "Enter") {
          event.preventDefault();
          onContinue();
        }
        return;
      }
      const numeric = Number(event.key);
      if (numeric >= 1 && numeric <= options.length) {
        event.preventDefault();
        setChoice(numeric - 1);
      }
      if (event.key === "Enter" && choice !== null) {
        event.preventDefault();
        submit({ choice_index: choice });
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [choice, options.length, result, submit, onContinue]);

  return (
    <div className="quiz">
      <h3 className="quiz-q">{payload.question || item.prompt}</h3>
      {payload.sentence ? (
        <div className="sentence-box">
          <div>{payload.sentence}</div>
          {payload.translation ? <div className="muted small">{payload.translation}</div> : null}
        </div>
      ) : null}
      <div className="options">
        {options.map((option, index) => {
          let cls = "option";
          if (result) {
            if (index === correctIndex) cls += " correct";
            else if (index === choice) cls += " wrong";
          } else if (index === choice) cls += " selected";
          return (
            <button
              key={index}
              className={cls}
              disabled={Boolean(result) || busy}
              onClick={() => setChoice(index)}
            >
              <span className="opt-key">{String.fromCharCode(65 + index)}</span>{option}
            </button>
          );
        })}
      </div>
      <ErrorLine error={error} />
      {result ? <Feedback correct={result.correct} text={result.explanation || result.reveal?.note} /> : null}
      {!result ? (
        <button className="primary-btn full" disabled={choice === null || busy} onClick={() => submit({ choice_index: choice })}>
          {busy ? "Checking…" : "Check"} <kbd>enter</kbd>
        </button>
      ) : (
        <button className="primary-btn full" onClick={onContinue}>Continue → <kbd>enter</kbd></button>
      )}
    </div>
  );
}

// ---------------- Listening ----------------
function ListeningModule({ item, locale, onAnswer, onContinue }) {
  const payload = item.payload || {};
  const options = payload.options || [];
  const [choice, setChoice] = useState(null);
  const [playing, setPlaying] = useState(false);
  const { result, busy, error, submit } = useSubmit(onAnswer);
  const correctIndex = result?.reveal?.correct_index;
  const audioText = payload.audio_text || payload.transcript;

  const play = useCallback(
    (rate = 1) => {
      setPlaying(true);
      speak(audioText, locale, rate);
      window.setTimeout(() => setPlaying(false), Math.max(1200, (audioText?.length || 10) * 90 * rate));
    },
    [audioText, locale]
  );

  useEffect(() => {
    const timer = window.setTimeout(() => play(1), 250);
    return () => window.clearTimeout(timer);
  }, [play]);

  useEffect(() => {
    function onKey(event) {
      if (result) {
        if (event.key === "Enter") {
          event.preventDefault();
          onContinue();
        }
        return;
      }
      if (event.key === "r") {
        event.preventDefault();
        play(1);
        return;
      }
      const numeric = Number(event.key);
      if (numeric >= 1 && numeric <= options.length) {
        event.preventDefault();
        setChoice(numeric - 1);
      }
      if (event.key === "Enter" && choice !== null) {
        event.preventDefault();
        submit({ choice_index: choice });
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [choice, options.length, result, submit, onContinue, play]);

  return (
    <div className="quiz">
      <h3 className="quiz-q">🎧 Listen and choose the correct meaning</h3>
      <div className="audio-player">
        <button className="play-btn" onClick={() => play(1)} aria-label="Play audio">▶ Play</button>
        <button className="ghost-btn small" onClick={() => play(0.7)}>🐢 Slow</button>
        <div className={`audio-wave${playing ? " playing" : ""}`} aria-hidden="true">
          {Array.from({ length: 28 }).map((_, index) => (
            <span key={index} className="wave-bar" style={{ height: `${20 + (index % 5) * 12}%` }} />
          ))}
        </div>
      </div>
      <div className="options">
        {options.map((option, index) => {
          let cls = "option";
          if (result) {
            if (index === correctIndex) cls += " correct";
            else if (index === choice) cls += " wrong";
          } else if (index === choice) cls += " selected";
          return (
            <button key={index} className={cls} disabled={Boolean(result) || busy} onClick={() => setChoice(index)}>
              <span className="opt-key">{String.fromCharCode(65 + index)}</span>{option}
            </button>
          );
        })}
      </div>
      {result?.reveal?.transcript ? (
        <div className="reveal-box">
          <div className="row between">
            <strong>{result.reveal.transcript}</strong>
            <button className="icon-btn" onClick={() => speak(audioText, locale)} aria-label="Replay audio">🔊</button>
          </div>
          {result.reveal.reading ? <div className="muted small">{result.reveal.reading}</div> : null}
          {result.reveal.translation ? <p className="muted">{result.reveal.translation}</p> : null}
        </div>
      ) : null}
      <ErrorLine error={error} />
      {result ? <Feedback correct={result.correct} text={result.explanation} /> : null}
      {!result ? (
        <button className="primary-btn full" disabled={choice === null || busy} onClick={() => submit({ choice_index: choice })}>
          {busy ? "Checking…" : "Check"} <kbd>enter</kbd>
        </button>
      ) : (
        <button className="primary-btn full" onClick={onContinue}>Continue → <kbd>enter</kbd></button>
      )}
    </div>
  );
}

// ---------------- Shadowing ----------------
function ShadowingModule({ item, locale, onAnswer, onContinue }) {
  const payload = item.payload || {};
  const [recognizing, setRecognizing] = useState(false);
  const [heard, setHeard] = useState("");
  const [score, setScore] = useState(null);
  const [showTranslation, setShowTranslation] = useState(false);
  const recognizerRef = useRef(null);
  const supported = recognitionSupported();
  const { result, busy, error, submit } = useSubmit(onAnswer);
  const target = payload.text || item.answer;

  useEffect(() => () => recognizerRef.current?.stop?.(), []);

  function startRec() {
    if (!supported) return;
    const recognizer = createRecognizer(locale);
    if (!recognizer) return;
    recognizerRef.current = recognizer;
    setHeard("");
    setScore(null);
    setRecognizing(true);
    recognizer.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      setHeard(transcript);
      setScore(similarity(target, transcript));
    };
    recognizer.onerror = () => setRecognizing(false);
    recognizer.onend = () => setRecognizing(false);
    recognizer.start();
  }

  function finish() {
    const correct = score === null ? true : score >= 0.6;
    submit({ correct, text_answer: heard || undefined });
  }

  return (
    <div className="shadow">
      <h3 className="quiz-q">🎤 Listen, then repeat aloud</h3>
      <div className="shadow-target">
        <div className="shadow-text">{target}</div>
        {payload.reading ? <div className="muted small">{payload.reading}</div> : null}
        {payload.romaji ? <div className="fc-romaji">{payload.romaji}</div> : null}
        <div className="row gap10" style={{ marginTop: 10 }}>
          <button className="ghost-btn small" onClick={() => speak(payload.audio_text || target, locale)}>▶ Play</button>
          <button className="ghost-btn small" onClick={() => speak(payload.audio_text || target, locale, 0.7)}>🐢 Slow</button>
          <button className="ghost-btn small" onClick={() => setShowTranslation((value) => !value)}>
            {showTranslation ? "Hide" : "Show"} meaning
          </button>
        </div>
        {showTranslation && payload.translation ? <p className="muted" style={{ marginTop: 8 }}>{payload.translation}</p> : null}
      </div>

      <div className="shadow-record">
        {supported ? (
          <>
            <button className={`record-btn${recognizing ? " recording" : ""}`} onClick={startRec} disabled={recognizing || Boolean(result)}>
              {recognizing ? "● Listening…" : "🎙 Record & compare"}
            </button>
            {heard ? (
              <div className="heard-box">
                <div className="muted small">We heard:</div>
                <div>“{heard}”</div>
                {score !== null ? (
                  <div className={`score-tag ${score >= 0.6 ? "ok" : "warn"}`}>
                    Match: {Math.round(score * 100)}% {score >= 0.6 ? "great!" : "try again"}
                  </div>
                ) : null}
              </div>
            ) : null}
          </>
        ) : (
          <p className="muted small">Speech recognition isn't available in this browser — repeat aloud, then continue.</p>
        )}
      </div>

      {payload.tip ? <p className="tip">💡 {payload.tip}</p> : null}
      <ErrorLine error={error} />
      {result ? <Feedback correct={result.correct} text="Saved to your speaking history." /> : null}
      {!result ? (
        <button className="primary-btn full" disabled={busy} onClick={finish}>
          {score === null ? "I practised it →" : "Continue →"}
        </button>
      ) : (
        <button className="primary-btn full" onClick={onContinue}>Continue →</button>
      )}
    </div>
  );
}
