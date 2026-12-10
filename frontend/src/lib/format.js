/** Small presentation helpers shared across pages. */

export function timeAgo(iso, now = Date.now()) {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return "";
  const seconds = Math.max(0, now - then) / 1000;
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  if (seconds < 604800) return `${Math.floor(seconds / 86400)}d ago`;
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function weekday(iso) {
  return new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { weekday: "short" });
}

export function formatDate(iso, locale) {
  if (!iso) return "";
  return new Date(iso).toLocaleDateString(locale, { year: "numeric", month: "short", day: "numeric" });
}

export function plural(count, singular, pluralForm) {
  if (count === 1) return `${count} ${singular}`;
  return `${count} ${pluralForm || `${singular}s`}`;
}

export function clampPercent(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return 0;
  return Math.max(0, Math.min(100, Math.round(number)));
}

export function dueLabel(iso, today = new Date().toISOString().slice(0, 10)) {
  if (!iso) return "";
  if (iso === today) return "Due today";
  if (iso < today) return "Overdue";
  return `Due ${formatDate(`${iso}T00:00:00`)}`;
}

/** XP needed to reach the next level from the dashboard payload. */
export function goalProgress(todayXp, goalXp) {
  if (!goalXp || goalXp <= 0) return 0;
  return clampPercent((todayXp / goalXp) * 100);
}

export function initials(name) {
  return (name || "?")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}
