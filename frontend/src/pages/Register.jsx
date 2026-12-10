import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../store";

const AVATARS = ["🙂", "🦊", "🐼", "🐯", "🐻", "🐨", "🦉", "🐸", "🐙", "🦄", "🐳", "🌱"];

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [languages, setLanguages] = useState([]);
  const [form, setForm] = useState({
    email: "", username: "", password: "", display_name: "", native_language: "en", avatar: "🦊",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { api.languages().then(setLanguages).catch(() => {}); }, []);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await register({ ...form, display_name: form.display_name || form.username });
      navigate("/");
    } catch (err) {
      setError(err.message || "Registration failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page reverse">
      <aside className="auth-hero">
        <div className="brand big">
          <span className="brand-mark">◍</span>
          <span className="brand-name">LingoSphere</span>
        </div>
        <h1>Your journey starts today.</h1>
        <p className="hero-sub">
          Create a free account and get an instant personalised learning path — starting with
          Japanese Foundations, with English, Korean, Chinese, Spanish, French and German ready when you are.
        </p>
        <ul className="hero-points">
          <li>🎯 A daily plan built around your goals</li>
          <li>🔥 Streaks, XP and achievements to keep momentum</li>
          <li>💬 Learn together with a global community</li>
        </ul>
      </aside>

      <section className="auth-form-wrap">
        <div className="auth-card">
          <h2>Create your account</h2>
          {error ? <div className="alert error">{error}</div> : null}
          <form onSubmit={submit}>
            <label htmlFor="email">Email</label>
            <input
              id="email"
              name="email"
              type="email"
              value={form.email}
              onChange={(e) => set("email", e.target.value)}
              placeholder="you@example.com"
              autoComplete="email"
              required
            />
            <div className="grid2">
              <div>
                <label htmlFor="username">Username</label>
                <input
                  id="username"
                  name="username"
                  type="text"
                  value={form.username}
                  onChange={(e) => set("username", e.target.value)}
                  placeholder="hanako"
                  autoComplete="username"
                  minLength={3}
                  maxLength={40}
                  required
                />
              </div>
              <div>
                <label htmlFor="display_name">Display name</label>
                <input
                  id="display_name"
                  name="display_name"
                  type="text"
                  value={form.display_name}
                  onChange={(e) => set("display_name", e.target.value)}
                  placeholder="Hanako"
                  maxLength={80}
                />
              </div>
            </div>
            <label htmlFor="password">Password</label>
            <input
              id="password"
              name="password"
              type="password"
              value={form.password}
              onChange={(e) => set("password", e.target.value)}
              placeholder="At least 8 characters"
              autoComplete="new-password"
              minLength={6}
              required
            />
            <p className="muted small" style={{ marginTop: 4 }}>Use at least 8 characters, including a letter.</p>
            <label htmlFor="native_language">I speak (native language)</label>
            <select id="native_language" value={form.native_language} onChange={(e) => set("native_language", e.target.value)}>
              {languages.map((l) => <option key={l.code} value={l.code}>{l.flag} {l.name} — {l.native_name}</option>)}
            </select>
            <label>Pick an avatar</label>
            <div className="avatar-picker">
              {AVATARS.map((a) => (
                <button
                  key={a}
                  type="button"
                  className={`avatar-opt${form.avatar === a ? " selected" : ""}`}
                  onClick={() => set("avatar", a)}
                  aria-label={`Choose avatar ${a}`}
                  aria-pressed={form.avatar === a}
                >
                  {a}
                </button>
              ))}
            </div>
            <button className="primary-btn full" type="submit" disabled={busy}>{busy ? "Creating…" : "Create account"}</button>
          </form>
          <p className="muted center" style={{ marginTop: 14 }}>
            Already have an account? <Link to="/login">Sign in</Link>
          </p>
        </div>
      </section>
    </div>
  );
}
