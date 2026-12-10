import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { EmptyState, ProgressBar, Skeleton, skillMeta } from "../components/ui";
import { ModuleSwitch } from "../components/modules";
import { useToast } from "../components/Toast";
import { useAuth } from "../store";
import { plural } from "../lib/format";
import { stopSpeaking } from "../speech";

export default function Review() {
  const navigate = useNavigate();
  const toast = useToast();
  const { refreshReview, setReviewDue } = useAuth();

  const [queue, setQueue] = useState(null);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [index, setIndex] = useState(0);
  const [reviewed, setReviewed] = useState(0);
  const [xpEarned, setXpEarned] = useState(0);
  const [again, setAgain] = useState(0);

  const load = useCallback(() => {
    setLoading(true);
    api
      .review(20)
      .then((data) => {
        setQueue(data.due || []);
        setStats(data.stats || null);
        setReviewDue(data.stats?.due ?? 0);
      })
      .catch((error) => toast.push(error.message, "error"))
      .finally(() => setLoading(false));
  }, [setReviewDue, toast]);

  useEffect(() => {
    load();
    return () => stopSpeaking();
  }, [load, again]);

  const card = queue?.[index];
  const locale = card?.course?.language?.tts_locale || "en-US";

  const answer = useCallback(
    async (payload) => {
      const result = await api.attempt({ item_id: card.item.id, ...payload });
      setReviewed((value) => value + 1);
      setXpEarned((value) => value + (result.xp_gained || 0));
      refreshReview();
      if (result.review) {
        const days = result.review.interval_days;
        toast.push(days <= 1 ? "Nice — back tomorrow." : `Scheduled again in ${plural(days, "day")}.`, "success", 2200);
      }
      return result;
    },
    [card, refreshReview, toast]
  );

  const next = useCallback(() => {
    stopSpeaking();
    setIndex((value) => value + 1);
  }, []);

  if (loading) {
    return (
      <div className="page">
        <div className="panel">
          <Skeleton lines={4} height={16} />
        </div>
      </div>
    );
  }

  const total = queue?.length || 0;
  const finished = total > 0 && index >= total;

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Review queue</h1>
          <p className="muted">Spaced repetition: the items you're about to forget, right on time.</p>
        </div>
        <button className="ghost-btn small" onClick={() => setAgain((value) => value + 1)}>Refresh</button>
      </div>

      {stats ? (
        <div className="stat-row">
          <StatCard icon="📥" value={stats.due} label="Due now" />
          <StatCard icon="🗂️" value={stats.total} label="In rotation" />
          <StatCard icon="🗝️" value={stats.mastered} label="Mastered" />
          <StatCard icon="📆" value={stats.upcoming_week} label="Next 7 days" />
        </div>
      ) : null}

      {!total ? (
        <div className="panel">
          <EmptyState
            icon="✅"
            title="Nothing due right now"
            hint="Answer a few activities in a lesson and they'll come back here on a schedule."
            action={<button className="primary-btn" onClick={() => navigate("/courses")}>Browse courses</button>}
          />
        </div>
      ) : finished ? (
        <div className="panel summary">
          <span className="summary-emoji">🧠</span>
          <h1>Review done</h1>
          <p className="muted">You reviewed {plural(reviewed, "activity", "activities")}.</p>
          <div className="summary-stats">
            <div><span className="sum-val">{reviewed}</span><span className="muted small">Reviewed</span></div>
            <div><span className="sum-val">+{xpEarned}</span><span className="muted small">XP earned</span></div>
            <div><span className="sum-val">{stats?.due ?? 0}</span><span className="muted small">Still due</span></div>
          </div>
          <div className="row gap10" style={{ marginTop: 16, justifyContent: "center" }}>
            <button className="ghost-btn" onClick={() => navigate("/")}>Dashboard</button>
            <button className="primary-btn" onClick={() => setAgain((value) => value + 1)}>Check again</button>
          </div>
        </div>
      ) : (
        <>
          <div className="row between small muted" style={{ marginBottom: 6 }}>
            <span>Card {index + 1} of {total}</span>
            <span>{card.lesson.title} · {card.course.language.flag} {card.course.title}</span>
          </div>
          <ProgressBar value={(index / total) * 100} color={skillMeta(card.item.kind).color} height={6} label="Review progress" />
          <div className="lesson-stage">
            <ModuleSwitch key={card.item.id} item={card.item} locale={locale} onAnswer={answer} onContinue={next} />
          </div>
        </>
      )}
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
