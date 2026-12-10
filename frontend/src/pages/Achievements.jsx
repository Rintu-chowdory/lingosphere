import { useEffect, useState } from "react";
import { api } from "../api";
import { EmptyState, ProgressBar, Skeleton } from "../components/ui";

const TIER = {
  bronze: { color: "#b45309", bg: "#fef3c7" },
  silver: { color: "#475569", bg: "#e2e8f0" },
  gold: { color: "#a16207", bg: "#fef08a" },
};

export default function Achievements() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    api
      .achievements()
      .then(setItems)
      .catch((cause) => setError(cause.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="page">
        <div className="panel"><Skeleton lines={3} height={18} /></div>
        <div className="achievement-grid">
          <div className="panel"><Skeleton lines={3} /></div>
          <div className="panel"><Skeleton lines={3} /></div>
        </div>
      </div>
    );
  }
  if (error) return <EmptyState icon="⚠️" title="Could not load achievements" hint={error} />;

  const earned = items.filter((item) => item.earned);
  const bonusXp = earned.reduce((sum, item) => sum + item.xp_reward, 0);
  const shown = items.filter((item) => (filter === "earned" ? item.earned : filter === "locked" ? !item.earned : true));

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Achievements</h1>
          <p className="muted">{earned.length} of {items.length} unlocked · {bonusXp} bonus XP earned</p>
        </div>
        <div className="tag-tabs" style={{ margin: 0 }}>
          {[
            { key: "all", label: "All" },
            { key: "earned", label: `Unlocked (${earned.length})` },
            { key: "locked", label: `Locked (${items.length - earned.length})` },
          ].map((option) => (
            <button
              key={option.key}
              className={`tag-tab${filter === option.key ? " active" : ""}`}
              onClick={() => setFilter(option.key)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      <div className="panel" style={{ marginBottom: 18 }}>
        <div className="row between">
          <strong>Collection progress</strong>
          <span className="muted small">{Math.round((earned.length / Math.max(1, items.length)) * 100)}%</span>
        </div>
        <ProgressBar value={(earned.length / Math.max(1, items.length)) * 100} color="#f59e0b" height={10} label="Collection progress" />
      </div>

      <div className="achievement-grid">
        {shown.map((achievement) => {
          const tier = TIER[achievement.tier] || TIER.bronze;
          return (
            <div key={achievement.id} className={`achievement-card${achievement.earned ? " earned" : " locked"}`}>
              <span className="ach-icon" style={{ background: tier.bg, color: tier.color }}>
                {achievement.earned ? achievement.icon : "🔒"}
              </span>
              <div className="ach-body">
                <div className="row between">
                  <strong>{achievement.title}</strong>
                  <span className="tier-tag" style={{ background: tier.bg, color: tier.color }}>{achievement.tier}</span>
                </div>
                <p className="muted small">{achievement.description}</p>
                {!achievement.earned && achievement.target > 0 ? (
                  <div style={{ marginTop: 6 }}>
                    <ProgressBar value={achievement.progress_percent} color={tier.color} height={6} label={`${achievement.title} progress`} />
                    <span className="muted small">{achievement.progress}/{achievement.target}</span>
                  </div>
                ) : null}
                <div className="row between" style={{ marginTop: 6 }}>
                  <span className="xp-badge">+{achievement.xp_reward} XP</span>
                  {achievement.earned ? (
                    <span className="muted small">Earned {new Date(achievement.earned_at).toLocaleDateString()}</span>
                  ) : <span className="muted small">Locked</span>}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
