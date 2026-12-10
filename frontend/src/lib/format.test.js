import { describe, expect, it } from "vitest";
import { clampPercent, dueLabel, formatDate, goalProgress, initials, plural, timeAgo, weekday } from "./format";

const NOW = new Date("2026-12-10T12:00:00Z").getTime();

describe("timeAgo", () => {
  it("describes recent timestamps", () => {
    expect(timeAgo(new Date(NOW - 20_000).toISOString(), NOW)).toBe("just now");
    expect(timeAgo(new Date(NOW - 5 * 60_000).toISOString(), NOW)).toBe("5m ago");
    expect(timeAgo(new Date(NOW - 3 * 3_600_000).toISOString(), NOW)).toBe("3h ago");
    expect(timeAgo(new Date(NOW - 2 * 86_400_000).toISOString(), NOW)).toBe("2d ago");
  });

  it("falls back to a date for old timestamps", () => {
    expect(timeAgo(new Date(NOW - 30 * 86_400_000).toISOString(), NOW)).toMatch(/\w{3} \d{1,2}/);
  });

  it("survives invalid input", () => {
    expect(timeAgo("not-a-date", NOW)).toBe("");
  });
});

describe("clampPercent", () => {
  it("rounds and clamps", () => {
    expect(clampPercent(42.4)).toBe(42);
    expect(clampPercent(-10)).toBe(0);
    expect(clampPercent(180)).toBe(100);
    expect(clampPercent(undefined)).toBe(0);
    expect(clampPercent("55")).toBe(55);
  });
});

describe("plural", () => {
  it("switches on count", () => {
    expect(plural(1, "day")).toBe("1 day");
    expect(plural(3, "day")).toBe("3 days");
    expect(plural(2, "activity", "activities")).toBe("2 activities");
  });
});

describe("goalProgress", () => {
  it("converts XP into a percentage", () => {
    expect(goalProgress(45, 90)).toBe(50);
    expect(goalProgress(120, 90)).toBe(100);
    expect(goalProgress(10, 0)).toBe(0);
  });
});

describe("dueLabel", () => {
  const today = "2026-12-10";
  it("labels due dates relative to today", () => {
    expect(dueLabel(today, today)).toBe("Due today");
    expect(dueLabel("2026-12-09", today)).toBe("Overdue");
    expect(dueLabel("2026-12-14", today)).toMatch(/^Due /);
    expect(dueLabel(null, today)).toBe("");
  });
});

describe("initials", () => {
  it("takes up to two initials", () => {
    expect(initials("Rintu Chowdory")).toBe("RC");
    expect(initials("learner")).toBe("L");
    expect(initials("")).toBe("?");
  });
});

describe("date helpers", () => {
  it("formats weekday and dates", () => {
    expect(weekday("2026-12-10")).toHaveLength(3);
    expect(formatDate("2026-12-10T00:00:00Z", "en-US")).toContain("2026");
    expect(formatDate(null)).toBe("");
  });
});
