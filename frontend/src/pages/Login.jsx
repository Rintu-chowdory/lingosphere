import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../store";

const LANG_CHIPS = ["🇬🇧 English", "🇯🇵 日本語", "🇰🇷 한국어", "🇨🇳 中文", "🇪🇸 Español", "🇫🇷 Français", "🇩🇪 Deutsch"];

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(identifier.trim(), password);
      navigate("/");
    } catch (err) {
      setError(err.message || "Login failed");
    } finally {
      setBusy(false);
    }
  }

  function useDemo() {
    setIdentifier("demo@lingosphere.app");
    setPassword("demo1234");
  }

  return (
    <div className="auth-page">
      <aside className="auth-hero">
        <div className="brand big">
          <span className="brand-mark">◍</span>
          <span className="brand-name">LingoSphere</span>
        </div>
        <h1>Learn languages the immersive way.</h1>
        <p className="hero-sub">
          Leveled courses, interactive vocabulary, grammar, listening and shadowing — with a
          personalised path and a community that keeps you going.
        </p>
        <div className="chip-wrap">
          {LANG_CHIPS.map((c) => <span key={c} className="lang-chip">{c}</span>)}
        </div>
        <ul className="hero-points">
          <li>📚 CEFR / JLPT / TOPIK / HSK aligned courses</li>
          <li>🎤 Shadowing &amp; listening with live speech</li>
          <li>📈 Progress analytics and weak-spot detection</li>
          <li>🏆 Achievements, streaks and leaderboards</li>
        </ul>
      </aside>

      <section className="auth-form-wrap">
        <div className="auth-card">
          <h2>Welcome back</h2>
          <p className="muted">Continue your learning journey.</p>
          {error ? <div className="alert error">{error}</div> : null}
          <form onSubmit={submit}>
            <label htmlFor="identifier">Email or username</label>
            <input
              id="identifier"
              name="identifier"
              type="text"
              value={identifier}
              onChange={(e) => setIdentifier(e.target.value)}
              placeholder="you@example.com"
              autoComplete="username"
              required
            />
            <label htmlFor="password">Password</label>
            <input
              id="password"
              name="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              autoComplete="current-password"
              required
            />
            <button className="primary-btn full" type="submit" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
          </form>
          <button className="ghost-btn full" onClick={useDemo} type="button">Use demo account</button>
          <p className="muted center" style={{ marginTop: 14 }}>
            New here? <Link to="/register">Create an account</Link>
          </p>
        </div>
      </section>
    </div>
  );
}
