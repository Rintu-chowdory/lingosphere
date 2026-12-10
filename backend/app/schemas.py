from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth ----------
class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(default="", max_length=80)
    native_language: str = Field(default="en", max_length=8)
    avatar: str = Field(default="🙂", max_length=16)


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=1, max_length=255)  # email or username
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    username: str
    display_name: str
    avatar: str
    native_language: str
    bio: str
    xp: int
    streak: int
    best_streak: int = 0
    created_at: datetime


class AuthResponse(BaseModel):
    token: str
    user: UserOut


class UpdateProfileRequest(BaseModel):
    display_name: str | None = Field(default=None, max_length=80)
    avatar: str | None = Field(default=None, max_length=16)
    bio: str | None = Field(default=None, max_length=280)
    native_language: str | None = Field(default=None, max_length=8)


class DeleteAccountRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)


# ---------- Catalog ----------
class LanguageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    name: str
    native_name: str
    flag: str
    script: str
    description: str
    speakers: str
    tts_locale: str
    is_active: bool


class CourseSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    level: str
    title: str
    subtitle: str
    description: str
    emoji: str
    color: str
    order_index: int
    language: LanguageOut
    lesson_count: int = 0
    completed_lessons: int = 0
    progress_percent: int = 0
    skills: list[str] = []


class ContentItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    kind: str
    order_index: int
    prompt: str
    answer: str
    explanation: str
    payload: dict[str, Any]
    points: int


class LessonSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    course_id: int
    title: str
    title_native: str
    description: str
    skill: str
    order_index: int
    xp_reward: int
    estimated_minutes: int
    item_count: int = 0
    status: str = "not_started"
    score: int = 0


class LessonDetail(LessonSummary):
    course: CourseSummary | None = None
    items: list[ContentItemOut] = []


class CourseDetailOut(BaseModel):
    course: CourseSummary
    lessons: list[LessonSummary]


class EnrollRequest(BaseModel):
    language_id: int
    current_level: str = Field(default="A1", max_length=8)
    target_level: str = Field(default="B1", max_length=8)
    daily_goal_minutes: int = Field(default=15, ge=5, le=240)


class EnrollmentOut(BaseModel):
    id: int
    language: LanguageOut
    current_level: str
    target_level: str
    daily_goal_minutes: int


# ---------- Learning ----------
class AttemptRequest(BaseModel):
    item_id: int
    choice_index: int | None = Field(default=None, ge=0, le=25)
    text_answer: str | None = Field(default=None, max_length=1000)
    correct: bool | None = Field(
        default=None, description="Self-assessment. Only accepted for vocabulary and shadowing activities."
    )
    duration_ms: int | None = Field(default=None, ge=0, le=3_600_000)


class ReviewState(BaseModel):
    due_on: date
    interval_days: int
    reps: int
    ease: float
    mastered: bool


class AttemptResult(BaseModel):
    correct: bool
    score: int
    xp_gained: int
    total_xp: int
    streak: int
    answer: str = ""
    explanation: str = ""
    review: ReviewState | None = None
    new_achievements: list[AchievementOut] = []


class CompleteLessonRequest(BaseModel):
    score: int = Field(ge=0, le=100)


class CompleteLessonResult(BaseModel):
    lesson_id: int
    status: str
    score: int
    xp_gained: int
    total_xp: int
    first_completion: bool
    next_lesson_id: int | None = None
    new_achievements: list[AchievementOut] = []


class ReviewItem(BaseModel):
    item: ContentItemOut
    lesson: LessonSummary
    course: CourseSummary
    due_on: date
    reps: int
    mastered: bool


class ReviewStats(BaseModel):
    total: int
    due: int
    mastered: int
    upcoming_week: int


class ReviewQueueOut(BaseModel):
    due: list[ReviewItem]
    stats: ReviewStats


# ---------- Progress ----------
class SkillStat(BaseModel):
    skill: str
    attempts: int
    correct: int
    accuracy: int


class CourseProgressOut(BaseModel):
    course: CourseSummary
    total_lessons: int
    completed_lessons: int
    progress_percent: int
    avg_score: int


class WeeklyXp(BaseModel):
    date: str
    xp: int


class DashboardOut(BaseModel):
    user: UserOut
    level: int
    level_title: str
    level_progress: int
    xp_to_next: int
    total_xp: int
    streak: int
    best_streak: int
    lessons_completed: int
    courses_enrolled: int
    accuracy: int
    study_minutes: int
    today_xp: int
    today_lessons: int
    daily_goal_minutes: int
    daily_goal_xp: int
    skill_stats: list[SkillStat]
    recent_activity: list[dict[str, Any]]
    weekly_xp: list[WeeklyXp]
    review: ReviewStats


# ---------- Recommendations ----------
class RecommendedLesson(BaseModel):
    lesson: LessonSummary
    course: CourseSummary
    reason: str
    priority: int


class RecommendationOut(BaseModel):
    focus_skill: str | None
    headline: str
    message: str
    recommended: list[RecommendedLesson]
    suggested_language: LanguageOut | None = None
    review_due: int = 0


# ---------- Achievements ----------
class AchievementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    title: str
    description: str
    icon: str
    tier: str
    xp_reward: int


class AchievementProgressOut(AchievementOut):
    metric: str | None = None
    target: int = 0
    progress: int = 0
    progress_percent: int = 0
    earned: bool = False
    earned_at: datetime | None = None


class UserAchievementOut(BaseModel):
    achievement: AchievementOut
    earned_at: datetime


# ---------- Community ----------
class PostAuthor(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    display_name: str
    avatar: str


class CommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    content: str
    created_at: datetime
    author: PostAuthor


class PostOut(BaseModel):
    id: int
    content: str
    tag: str
    language_code: str
    likes: int
    created_at: datetime
    author: PostAuthor
    mine: bool = False
    liked_by_me: bool = False
    comments: list[CommentOut] = []


class PostPage(BaseModel):
    items: list[PostOut]
    total: int
    limit: int
    offset: int
    has_more: bool


class CreatePostRequest(BaseModel):
    content: str = Field(min_length=1, max_length=1000)
    tag: Literal["general", "milestone", "tips", "question"] = "general"
    language_code: str = Field(default="", max_length=8)


class UpdatePostRequest(BaseModel):
    content: str = Field(min_length=1, max_length=1000)


class CreateCommentRequest(BaseModel):
    content: str = Field(min_length=1, max_length=500)


class LeaderboardEntry(BaseModel):
    rank: int
    user: PostAuthor
    xp: int
    streak: int
    is_me: bool = False
