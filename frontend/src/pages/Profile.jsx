import { useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../store";
import { LevelRing, Spinner } from "../components/ui";

const AVATARS = ["🙂", "🦊", "🐼", "🐯", "🐻", "🐨", "🦉", "🐸", "🐙", "🦄", "🐳", "🌱"];

export default function Profile() {
  const { user, setUser, logout } = useAuth();
  const [languages, setLanguages] = useState([]);
  const [dash, setDash] = useState(null);
  const [enrollments, setEnrollments] = useState([]);
  const [form, setForm] = useState({ display_name: "", avatar: "🙂", bio: "", native_language: "en" });
  const [saved, setSaved] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (user) {
      setForm({
        display_name: user.display_name || "",
        avatar: user.avatar || "🙂",
        bio: user.bio || "",
        native_language: user.native_language || "en",
      });
    }
    Promise.all([api.languages(), api.dashboard(), api.enrollments()])
      .then(([l, d, e]) => { setLanguages(l); setDash(d); setEnrollments(e); })
      .finally(() => setLoading(false));
  }, [user]);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  async function save(e) {
    e.preventDefault();
    const updated = await api.updateMe(form);
    setUser(updated);
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  }

  if (loading) return <Spinner />;

  return (
    <div className="page">
      <div className="page-head"><div><h1>Profile</h1><p className="muted">Manage your account and learning goals.</p></div></div>

      <div className="cols">
        <section className="col-main">
          <form className="panel" onSubmit={save}>
            <h2>Account details</h2>
            <label>Display name</label>
            <input value={form.display_name} onChange={(e) => set("display_name", e.target.value)} />
            <label>Bio</label>
            <textarea rows={2} value={form.bio} onChange={(e) => set("bio", e.target.value)} maxLength={280} placeholder="Tell the community about your goals…" />
            <label>Native language</label>
            <select value={form.native_language} onChange={(e) => set("native_language", e.target.value)}>
              {languages.map((l) => <option key={l.code} value={l.code}>{l.flag} {l.name}</option>)}
            </select>
            <label>Avatar</label>
            <div className="avatar-picker">
              {AVATARS.map((a) => (
                <button key={a} type="button" className={`avatar-opt${form.avatar === a ? " selected" : ""}`} onClick={() => set("avatar", a)}>{a}</button>
              ))}
            </div>
            <div className="row gap10" style={{ marginTop: 12 }}>
              <button className="primary-btn" type="submit">Save changes</button>
              {saved ? <span className="pill ok">Saved ✓</span> : null}
            </div>
          </form>

          <div className="panel">
            <h2>Languages you're learning</h2>
            {enrollments.length ? (
              <div className="stack">
                {enrollments.map((e) => (
                  <div key={e.id} className="row between enroll-row">
                    <span>{e.language.flag} <strong>{e.language.name}</strong> <span className="muted small">({e.language.native_name})</span></span>
                    <span className="pill">{e.current_level} → {e.target_level} · {e.daily_goal_minutes}m/day</span>
                  </div>
                ))}
              </div>
            ) : <p className="muted">No languages yet.</p>}
          </div>
        </section>

        <aside className="col-side">
          <div className="panel center-panel">
            <span className="profile-avatar">{user?.avatar}</span>
            <h2>{user?.display_name || user?.username}</h2>
            <p className="muted small">@{user?.username} · {user?.email}</p>
            {dash ? (
              <>
                <LevelRing level={dash.level} size={84} />
                <h3>{dash.level_title}</h3>
                <div className="stat-row compact">
                  <MiniStat icon="⭐" v={dash.total_xp} />
                  <MiniStat icon="🔥" v={dash.streak} />
                  <MiniStat icon="📘" v={dash.lessons_completed} />
                </div>
              </>
            ) : null}
            <button className="ghost-btn full" onClick={logout}>Log out</button>
          </div>
        </aside>
      </div>
    </div>
  );
}

function MiniStat({ icon, v }) {
  return <div className="mini-stat"><span>{icon}</span><strong>{v}</strong></div>;
}
