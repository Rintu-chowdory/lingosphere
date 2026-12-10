import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { useAuth } from "../store";
import { EmptyState, Skeleton } from "../components/ui";
import { useToast } from "../components/Toast";
import { timeAgo } from "../lib/format";

const PAGE_SIZE = 10;

const TAGS = [
  { key: "all", label: "All", icon: "🌐" },
  { key: "milestone", label: "Milestones", icon: "🎉" },
  { key: "tips", label: "Tips", icon: "💡" },
  { key: "question", label: "Questions", icon: "❓" },
  { key: "general", label: "General", icon: "💬" },
];

export default function Community() {
  const { user } = useAuth();
  const toast = useToast();
  const [posts, setPosts] = useState([]);
  const [total, setTotal] = useState(0);
  const [hasMore, setHasMore] = useState(false);
  const [leaders, setLeaders] = useState([]);
  const [languages, setLanguages] = useState([]);
  const [tab, setTab] = useState("all");
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [content, setContent] = useState("");
  const [tag, setTag] = useState("general");
  const [langCode, setLangCode] = useState("");
  const [posting, setPosting] = useState(false);

  const loadFeed = useCallback(
    async (nextTab = tab, offset = 0) => {
      const page = await api.posts({ limit: PAGE_SIZE, offset, tag: nextTab === "all" ? undefined : nextTab });
      setTotal(page.total);
      setHasMore(page.has_more);
      setPosts((current) => (offset === 0 ? page.items : [...current, ...page.items]));
    },
    [tab]
  );

  useEffect(() => {
    let active = true;
    setLoading(true);
    Promise.all([loadFeed(tab, 0), api.leaderboard(), api.languages()])
      .then(([, leaderboard, langs]) => {
        if (!active) return;
        setLeaders(leaderboard);
        setLanguages(langs);
      })
      .catch((error) => toast.push(error.message, "error"))
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [tab, loadFeed, toast]);

  async function submitPost(event) {
    event.preventDefault();
    const trimmed = content.trim();
    if (!trimmed) return;
    setPosting(true);
    try {
      const post = await api.createPost({ content: trimmed, tag, language_code: langCode });
      setPosts((current) => [post, ...current]);
      setTotal((value) => value + 1);
      setContent("");
      toast.push("Posted!", "success", 1800);
    } catch (error) {
      toast.push(error.message, "error");
    } finally {
      setPosting(false);
    }
  }

  async function loadMore() {
    setLoadingMore(true);
    try {
      await loadFeed(tab, posts.length);
    } catch (error) {
      toast.push(error.message, "error");
    } finally {
      setLoadingMore(false);
    }
  }

  async function toggleLike(post) {
    const optimistic = !post.liked_by_me;
    setPosts((current) =>
      current.map((item) =>
        item.id === post.id
          ? { ...item, liked_by_me: optimistic, likes: Math.max(0, item.likes + (optimistic ? 1 : -1)) }
          : item
      )
    );
    try {
      const result = await api.likePost(post.id);
      setPosts((current) =>
        current.map((item) => (item.id === post.id ? { ...item, likes: result.likes, liked_by_me: result.liked_by_me } : item))
      );
    } catch (error) {
      setPosts((current) => current.map((item) => (item.id === post.id ? post : item)));
      toast.push(error.message, "error");
    }
  }

  async function addComment(post, text) {
    if (!text.trim()) return;
    try {
      const comment = await api.addComment(post.id, text.trim());
      setPosts((current) =>
        current.map((item) => (item.id === post.id ? { ...item, comments: [...item.comments, comment] } : item))
      );
    } catch (error) {
      toast.push(error.message, "error");
    }
  }

  async function removePost(post) {
    if (!window.confirm("Delete this post?")) return;
    try {
      await api.deletePost(post.id);
      setPosts((current) => current.filter((item) => item.id !== post.id));
      setTotal((value) => Math.max(0, value - 1));
      toast.push("Post deleted", "success", 1800);
    } catch (error) {
      toast.push(error.message, "error");
    }
  }

  if (loading) {
    return (
      <div className="page">
        <div className="panel"><Skeleton lines={3} height={16} /></div>
        <div className="panel"><Skeleton lines={4} /></div>
      </div>
    );
  }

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
                onChange={(event) => setContent(event.target.value)}
                rows={2}
                maxLength={1000}
                aria-label="Post content"
              />
            </div>
            <div className="row between wrap" style={{ marginTop: 10 }}>
              <div className="row gap8">
                <select value={tag} onChange={(event) => setTag(event.target.value)} className="mini-select" aria-label="Post tag">
                  <option value="general">💬 General</option>
                  <option value="milestone">🎉 Milestone</option>
                  <option value="tips">💡 Tip</option>
                  <option value="question">❓ Question</option>
                </select>
                <select value={langCode} onChange={(event) => setLangCode(event.target.value)} className="mini-select" aria-label="Language">
                  <option value="">🌐 Language</option>
                  {languages.map((language) => (
                    <option key={language.code} value={language.code}>{language.flag} {language.name}</option>
                  ))}
                </select>
              </div>
              <div className="row gap10">
                <span className="muted small">{content.length}/1000</span>
                <button className="primary-btn" type="submit" disabled={posting || !content.trim()}>
                  {posting ? "Posting…" : "Post"}
                </button>
              </div>
            </div>
          </form>

          <div className="tag-tabs">
            {TAGS.map((option) => (
              <button
                key={option.key}
                className={`tag-tab${tab === option.key ? " active" : ""}`}
                onClick={() => setTab(option.key)}
              >
                {option.icon} {option.label}
              </button>
            ))}
          </div>

          {posts.length ? (
            <div className="feed">
              {posts.map((post) => (
                <PostCard
                  key={post.id}
                  post={post}
                  me={user}
                  onLike={toggleLike}
                  onComment={addComment}
                  onDelete={removePost}
                />
              ))}
              {hasMore ? (
                <button className="ghost-btn full" onClick={loadMore} disabled={loadingMore}>
                  {loadingMore ? "Loading…" : `Load more (${total - posts.length} left)`}
                </button>
              ) : (
                <p className="muted small center">That's everything · {total} posts</p>
              )}
            </div>
          ) : <EmptyState icon="🫥" title="No posts here yet" hint="Be the first to share something!" />}
        </section>

        <aside className="col-side">
          <div className="panel">
            <h2>🏆 Leaderboard</h2>
            <ul className="leaderboard">
              {leaders.map((entry) => (
                <li key={entry.rank} className={entry.is_me ? "me" : ""}>
                  <span className={`rank r${entry.rank <= 3 ? entry.rank : ""}`}>{entry.rank}</span>
                  <span className="lb-avatar">{entry.user.avatar}</span>
                  <span className="lb-name">{entry.user.display_name || entry.user.username}{entry.is_me ? " (you)" : ""}</span>
                  <span className="lb-xp">⭐ {entry.xp}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="panel accent">
            <h2>🔥 Streak club</h2>
            <p className="muted small">Learners with the longest active streaks this week.</p>
            <ul className="leaderboard">
              {[...leaders].sort((a, b) => b.streak - a.streak).slice(0, 5).map((entry, index) => (
                <li key={entry.rank}>
                  <span className="rank">{index + 1}</span>
                  <span className="lb-avatar">{entry.user.avatar}</span>
                  <span className="lb-name">{entry.user.username}</span>
                  <span className="lb-xp">🔥 {entry.streak}d</span>
                </li>
              ))}
            </ul>
          </div>
        </aside>
      </div>
    </div>
  );
}

function PostCard({ post, me, onLike, onComment, onDelete }) {
  const [showComment, setShowComment] = useState(false);
  const [text, setText] = useState("");
  const tagIcon = { milestone: "🎉", tips: "💡", question: "❓", general: "💬" }[post.tag] || "💬";

  async function send(event) {
    event.preventDefault();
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
        {post.mine ? (
          <button className="icon-btn" onClick={() => onDelete(post)} title="Delete post" aria-label="Delete post">🗑</button>
        ) : null}
      </div>
      <p className="post-content">{post.content}</p>
      <div className="post-actions">
        <button className={`act${post.liked_by_me ? " liked" : ""}`} onClick={() => onLike(post)} aria-pressed={post.liked_by_me}>
          {post.liked_by_me ? "❤️" : "🤍"} {post.likes}
        </button>
        <button className="act" onClick={() => setShowComment((value) => !value)}>
          💬 {post.comments.length} comment{post.comments.length === 1 ? "" : "s"}
        </button>
      </div>
      {(showComment || post.comments.length > 0) && (
        <div className="comments">
          {post.comments.map((comment) => (
            <div key={comment.id} className="comment">
              <span className="lb-avatar small">{comment.author.avatar}</span>
              <div>
                <strong className="small">{comment.author.display_name || comment.author.username}</strong>
                <p className="small" style={{ margin: 0 }}>{comment.content}</p>
              </div>
            </div>
          ))}
          <form className="comment-form" onSubmit={send}>
            <span className="lb-avatar small">{me?.avatar}</span>
            <input
              value={text}
              onChange={(event) => setText(event.target.value)}
              placeholder="Write a comment…"
              maxLength={500}
              aria-label="Comment"
            />
            <button className="ghost-btn small" type="submit" disabled={!text.trim()}>Send</button>
          </form>
        </div>
      )}
    </div>
  );
}
