import { useEffect, useState } from "react";
import { api } from "../api";
import { Spinner, ProgressBar } from "../components/ui";

const TIER = {
  bronze: { color: "#b45309", bg: "#fef3c7" },
  silver: { color: "#475569", bg: "#e2e8f0" },
  gold: { color: "#a16207", bg: "#fef08a" },
};

export default function Achievements() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.achievements().then(setItems).finally(() => setLoading(false));
  }, []);

  if (loading) return <Spinner label="Loading achievements…" />;

  const earned = items.filter((a) => a.earned);
  const totalXp = earned.reduce((s, a) => s + a.xp_reward, 0);

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Achievements</h1>
          <p className="muted">{earned.length} of {items.length} unlocked · {totalXp} bonus XP earned</p>
        </div>
      </div>

      <div className="panel" style={{ marginBottom: 18 }}>
        <div className="row between">
          <strong>Collection progress</strong>
          <span className="muted small">{Math.round((earned.length / Math.max(1, items.length)) * 100)}%</span>
        </div>
        <ProgressBar value={(earned.length / Math.max(1, items.length)) * 100} color="#f59e0b" height={10} />
      </div>

      <div className="achievement-grid">
        {items.map((a) => {
          const tier = TIER[a.tier] || TIER.bronze;
          return (
            <div key={a.id} className={`achievement-card${a.earned ? " earned" : " locked"}`}>
              <span className="ach-icon" style={{ background: tier.bg, color: tier.color }}>{a.earned ? a.icon : "🔒"}</span>
              <div className="ach-body">
                <div className="row between">
                  <strong>{a.title}</strong>
                  <span className="tier-tag" style={{ background: tier.bg, color: tier.color }}>{a.tier}</span>
                </div>
                <p className="muted small">{a.description}</p>
                <div className="row between" style={{ marginTop: 6 }}>
                  <span className="xp-badge">+{a.xp_reward} XP</span>
                  {a.earned ? <span className="muted small">Earned {new Date(a.earned_at).toLocaleDateString()}</span> : <span className="muted small">Locked</span>}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
