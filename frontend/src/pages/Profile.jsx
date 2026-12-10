import { useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../store";
import { useTheme } from "../theme";
import { LevelRing, Spinner } from "../components/ui";
import { useToast } from "../components/Toast";

const AVATARS = ["🙂", "🦊", "🐼", "🐯", "🐻", "🐨", "🦉", "🐸", "🐙", "🦄", "🐳", "🌱"];

export default function Profile() {
  const { user, setUser, logout } = useAuth();
  const { theme, setTheme } = useTheme();
  const toast = useToast();

  const [languages, setLanguages] = useState([]);
  const [dash, setDash] = useState(null);
  const [enrollments, setEnrollments] = useState([]);
  const [form, setForm] = useState({ display_name: "", avatar: "🙂", bio: "", native_language: "en" });
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [deletePassword, setDeletePassword] = useState("");
  const [deleting, setDeleting] = useState(false);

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
      .then(([langs, dashboard, enrollmentRows]) => {
        setLanguages(langs);
        setDash(dashboard);
        setEnrollments(enrollmentRows);
      })
      .catch((error) => toast.push(error.message, "error"))
      .finally(() => setLoading(false));
  }, [user, toast]);

  const set = (key, value) => setForm((current) => ({ ...current, [key]: value }));

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const updated = await api.updateMe(form);
      setUser(updated);
      toast.push("Profile saved", "success", 1800);
    } catch (error) {
      toast.push(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function changeGoal(enrollment, minutes) {
    try {
      const updated = await api.enroll({
        language_id: enrollment.language.id,
        current_level: enrollment.current_level,
        target_level: enrollment.target_level,
        daily_goal_minutes: minutes,
      });
      setEnrollments((current) => current.map((item) => (item.id === enrollment.id ? { ...item, ...updated } : item)));
      toast.push("Daily goal updated", "success", 1600);
    } catch (error) {
      toast.push(error.message, "error");
    }
  }

  async function removeLanguage(enrollment) {
    if (!window.confirm(`Stop learning ${enrollment.language.name}? Your progress is kept.`)) return;
    try {
      await api.unenroll(enrollment.language.id);
      setEnrollments((current) => current.filter((item) => item.id !== enrollment.id));
    } catch (error) {
      toast.push(error.message, "error");
    }
  }

  async function deleteAccount(event) {
    event.preventDefault();
    if (!deletePassword) return;
    if (!window.confirm("Delete your account and all learning data? This cannot be undone.")) return;
    setDeleting(true);
    try {
      await api.deleteAccount(deletePassword);
      toast.push("Account deleted", "success");
      logout();
    } catch (error) {
      toast.push(error.message, "error");
    } finally {
      setDeleting(false);
    }
  }

  if (loading) return <Spinner />;

  return (
    <div className="page">
      <div className="page-head"><div><h1>Profile</h1><p className="muted">Manage your account and learning goals.</p></div></div>

      <div className="cols">
        <section className="col-main">
          <form className="panel" onSubmit={save}>
            <h2>Account details</h2>
            <label htmlFor="display-name">Display name</label>
            <input id="display-name" value={form.display_name} onChange={(event) => set("display_name", event.target.value)} maxLength={80} />
            <label htmlFor="bio">Bio</label>
            <textarea
              id="bio"
              rows={2}
              value={form.bio}
              onChange={(event) => set("bio", event.target.value)}
              maxLength={280}
              placeholder="Tell the community about your goals…"
            />
            <label htmlFor="native-language">Native language</label>
            <select id="native-language" value={form.native_language} onChange={(event) => set("native_language", event.target.value)}>
              {languages.map((language) => (
                <option key={language.code} value={language.code}>{language.flag} {language.name}</option>
              ))}
            </select>
            <label>Avatar</label>
            <div className="avatar-picker">
              {AVATARS.map((avatar) => (
                <button
                  key={avatar}
                  type="button"
                  className={`avatar-opt${form.avatar === avatar ? " selected" : ""}`}
                  onClick={() => set("avatar", avatar)}
                  aria-label={`Choose avatar ${avatar}`}
                >
                  {avatar}
                </button>
              ))}
            </div>
            <div className="row gap10" style={{ marginTop: 12 }}>
              <button className="primary-btn" type="submit" disabled={saving}>{saving ? "Saving…" : "Save changes"}</button>
            </div>
          </form>

          <div className="panel">
            <h2>Languages you're learning</h2>
            {enrollments.length ? (
              <div className="stack">
                {enrollments.map((enrollment) => (
                  <div key={enrollment.id} className="row between enroll-row wrap">
                    <span>
                      {enrollment.language.flag} <strong>{enrollment.language.name}</strong>{" "}
                      <span className="muted small">({enrollment.language.native_name})</span>
                    </span>
                    <span className="row gap8">
                      <span className="pill">{enrollment.current_level} → {enrollment.target_level}</span>
                      <select
                        className="mini-select"
                        value={enrollment.daily_goal_minutes}
                        onChange={(event) => changeGoal(enrollment, Number(event.target.value))}
                        aria-label={`Daily goal for ${enrollment.language.name}`}
                      >
                        {[5, 10, 15, 20, 30, 45, 60].map((minutes) => (
                          <option key={minutes} value={minutes}>{minutes} min/day</option>
                        ))}
                      </select>
                      <button className="icon-btn" onClick={() => removeLanguage(enrollment)} title="Stop learning" aria-label="Stop learning">
                        ✕
                      </button>
                    </span>
                  </div>
                ))}
              </div>
            ) : <p className="muted">No languages yet.</p>}
          </div>

          <div className="panel">
            <h2>Appearance</h2>
            <p className="muted small">Pick the theme you like best. It is remembered on this device.</p>
            <div className="row gap8">
              <button className={`chip${theme === "light" ? " active" : ""}`} onClick={() => setTheme("light")}>☀️ Light</button>
              <button className={`chip${theme === "dark" ? " active" : ""}`} onClick={() => setTheme("dark")}>🌙 Dark</button>
            </div>
          </div>

          <form className="panel danger-panel" onSubmit={deleteAccount}>
            <h2>Delete account</h2>
            <p className="muted small">
              This removes your profile, progress, review history and posts. The shared demo account cannot be deleted.
            </p>
            <div className="row gap8 wrap">
              <input
                type="password"
                placeholder="Confirm your password"
                value={deletePassword}
                onChange={(event) => setDeletePassword(event.target.value)}
                autoComplete="current-password"
                aria-label="Confirm password"
              />
              <button className="danger-btn" type="submit" disabled={!deletePassword || deleting}>
                {deleting ? "Deleting…" : "Delete my account"}
              </button>
            </div>
          </form>
        </section>

        <aside className="col-side">
          <div className="panel center-panel">
            <span className="profile-avatar">{user?.avatar}</span>
            <h2>{user?.display_name || user?.username}</h2>
            <p className="muted small">@{user?.username} · {user?.email}</p>
            {dash ? (
              <>
                <LevelRing level={dash.level} size={84} percent={dash.level_progress} />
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
