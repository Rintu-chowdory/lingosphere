import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { useAuth } from "../store";
import { EmptyState, Spinner } from "../components/ui";

const TAGS = [
  { key: "all", label: "All", icon: "🌐" },
  { key: "milestone", label: "Milestones", icon: "🎉" },
  { key: "tips", label: "Tips", icon: "💡" },
  { key: "question", label: "Questions", icon: "❓" },
  { key: "general", label: "General", icon: "💬" },
];

function timeAgo(iso) {
  const then = new Date(iso).getTime();
  const diff = Math.max(0, Date.now() - then) / 1000;
  if (diff < 60) return "just now";
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
  return `${Math.floor(diff / 86400)}d ago`;
}

export default function Community() {
  const { user } = useAuth();
  const [posts, setPosts] = useState([]);
  const [leaders, setLeaders] = useState([]);
  const [languages, setLanguages] = useState([]);
  const [tab, setTab] = useState("all");
  const [loading, setLoading] = useState(true);
  const [content, setContent] = useState("");
  const [tag, setTag] = useState("general");
  const [langCode, setLangCode] = useState("");
  const [posting, setPosting] = useState(false);

  useEffect(() => {
    Promise.all([api.posts(), api.leaderboard(), api.languages()])
      .then(([p, l, langs]) => { setPosts(p); setLeaders(l); setLanguages(langs); })
      .finally(() => setLoading(false));
  }, []);

  const visible = useMemo(() => (tab === "all" ? posts : posts.filter((p) => p.tag === tab)), [posts, tab]);

  async function submitPost(e) {
    e.preventDefault();
    if (!content.trim()) return;
    setPosting(true);
    try {
      const p = await api.createPost({ content: content.trim(), tag, language_code: langCode });
      setPosts((cur) => [p, ...cur]);
      setContent("");
    } finally {
      setPosting(false);
    }
  }

  async function toggleLike(post) {
    const res = await api.likePost(post.id);
    setPosts((cur) => cur.map((p) => (p.id === post.id ? { ...p, likes: res.likes, liked_by_me: res.liked_by_me } : p)));
  }

  async function comment(post, text) {
    if (!text.trim()) return;
    const c = await api.addComment(post.id, text.trim());
    setPosts((cur) => cur.map((p) => (p.id === post.id ? { ...p, comments: [...p.comments, c] } : p)));
  }

  if (loading) return <Spinner label="Loading community…" />;

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Community</h1>
          <p className="muted">Share wins, ask questions and cheer on fellow learners.</p>
        </div>
      </div>

      <div className="cols">
        <section className="col-main">
          <form className="panel composer" onSubmit={submitPost}>
            <div className="row gap10 composer-top">
              <span className="avatar-btn static">{user?.avatar}</span>
              <textarea
                placeholder="Share an update, a tip, or a question…"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                rows={2}
                maxLength={1000}
              />
            </div>
            <div className="row between" style={{ marginTop: 10 }}>
              <div className="row gap8">
                <select value={tag} onChange={(e) => setTag(e.target.value)} className="mini-select">
                  <option value="general">💬 General</option>
                  <option value="milestone">🎉 Milestone</option>
                  <option value="tips">💡 Tip</option>
                  <option value="question">❓ Question</option>
                </select>
                <select value={langCode} onChange={(e) => setLangCode(e.target.value)} className="mini-select">
                  <option value="">🌐 Language</option>
                  {languages.map((l) => <option key={l.code} value={l.code}>{l.flag} {l.name}</option>)}
                </select>
              </div>
              <button className="primary-btn" type="submit" disabled={posting || !content.trim()}>{posting ? "Posting…" : "Post"}</button>
            </div>
          </form>

          <div className="tag-tabs">
            {TAGS.map((t) => (
              <button key={t.key} className={`tag-tab${tab === t.key ? " active" : ""}`} onClick={() => setTab(t.key)}>
                {t.icon} {t.label}
              </button>
            ))}
          </div>

          {visible.length ? (
            <div className="feed">
              {visible.map((p) => (
                <PostCard key={p.id} post={p} me={user} onLike={toggleLike} onComment={comment} />
              ))}
            </div>
          ) : <EmptyState icon="🫥" title="No posts here yet" hint="Be the first to share something!" />}
        </section>

        <aside className="col-side">
          <div className="panel">
            <h2>🏆 Leaderboard</h2>
            <ul className="leaderboard">
              {leaders.map((e) => (
                <li key={e.rank} className={e.is_me ? "me" : ""}>
                  <span className={`rank r${e.rank <= 3 ? e.rank : ""}`}>{e.rank}</span>
                  <span className="lb-avatar">{e.user.avatar}</span>
                  <span className="lb-name">{e.user.display_name || e.user.username}{e.is_me ? " (you)" : ""}</span>
                  <span className="lb-xp">⭐ {e.xp}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="panel accent">
            <h2>🔥 Streak club</h2>
            <p className="muted small">Learners with the longest active streaks this week.</p>
            <ul className="leaderboard">
              {[...leaders].sort((a, b) => b.streak - a.streak).slice(0, 5).map((e, i) => (
                <li key={e.rank}>
                  <span className="rank">{i + 1}</span>
                  <span className="lb-avatar">{e.user.avatar}</span>
                  <span className="lb-name">{e.user.username}</span>
                  <span className="lb-xp">🔥 {e.streak}d</span>
                </li>
              ))}
            </ul>
          </div>
        </aside>
      </div>
    </div>
  );
}

function PostCard({ post, me, onLike, onComment }) {
  const [showComment, setShowComment] = useState(false);
  const [text, setText] = useState("");
  const tagIcon = { milestone: "🎉", tips: "💡", question: "❓", general: "💬" }[post.tag] || "💬";

  async function send(e) {
    e.preventDefault();
    await onComment(post, text);
    setText("");
  }

  return (
    <div className="post-card">
      <div className="post-head">
        <span className="lb-avatar big">{post.author.avatar}</span>
        <div>
          <strong>{post.author.display_name || post.author.username}</strong>
          <div className="muted small">@{post.author.username} · {timeAgo(post.created_at)}</div>
        </div>
        <span className="pill">{tagIcon} {post.tag}</span>
      </div>
      <p className="post-content">{post.content}</p>
      <div className="post-actions">
        <button className={`act${post.liked_by_me ? " liked" : ""}`} onClick={() => onLike(post)}>
          {post.liked_by_me ? "❤️" : "🤍"} {post.likes}
        </button>
        <button className="act" onClick={() => setShowComment((s) => !s)}>💬 {post.comments.length} comment{post.comments.length === 1 ? "" : "s"}</button>
      </div>
      {(showComment || post.comments.length > 0) && (
        <div className="comments">
          {post.comments.map((c) => (
            <div key={c.id} className="comment">
              <span className="lb-avatar small">{c.author.avatar}</span>
              <div>
                <strong className="small">{c.author.display_name || c.author.username}</strong>
                <p className="small" style={{ margin: 0 }}>{c.content}</p>
              </div>
            </div>
          ))}
          <form className="comment-form" onSubmit={send}>
            <span className="lb-avatar small">{me?.avatar}</span>
            <input value={text} onChange={(e) => setText(e.target.value)} placeholder="Write a comment…" maxLength={500} />
            <button className="ghost-btn small" type="submit" disabled={!text.trim()}>Send</button>
          </form>
        </div>
      )}
    </div>
  );
}
