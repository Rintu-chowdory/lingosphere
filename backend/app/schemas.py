from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth ----------
class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=6, max_length=128)
    display_name: str = Field(default="", max_length=80)
    native_language: str = "en"
    avatar: str = "🙂"


class LoginRequest(BaseModel):
    identifier: str  # email or username
    password: str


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
    created_at: datetime


class AuthResponse(BaseModel):
    token: str
    user: UserOut


class UpdateProfileRequest(BaseModel):
    display_name: Optional[str] = Field(default=None, max_length=80)
    avatar: Optional[str] = Field(default=None, max_length=16)
    bio: Optional[str] = Field(default=None, max_length=280)
    native_language: Optional[str] = None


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


# ---------- Learning ----------
class AttemptRequest(BaseModel):
    item_id: int
    user_answer: str = ""
    correct: bool
    score: int = 0


class AttemptResult(BaseModel):
    correct: bool
    score: int
    xp_gained: int
    total_xp: int
    streak: int
    new_achievements: list["AchievementOut"] = []


class CompleteLessonRequest(BaseModel):
    score: int = Field(ge=0, le=100)


class CompleteLessonResult(BaseModel):
    lesson_id: int
    status: str
    score: int
    xp_gained: int
    total_xp: int
    new_achievements: list["AchievementOut"] = []
    next_lesson_id: Optional[int] = None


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


class DashboardOut(BaseModel):
    user: UserOut
    level: int
    level_title: str
    xp_to_next: int
    total_xp: int
    streak: int
    lessons_completed: int
    courses_enrolled: int
    accuracy: int
    study_minutes: int
    skill_stats: list[SkillStat]
    recent_activity: list[dict[str, Any]]
    weekly_xp: list[dict[str, Any]]


# ---------- Recommendations ----------
class RecommendedLesson(BaseModel):
    lesson: LessonSummary
    course: CourseSummary
    reason: str
    priority: int


class RecommendationOut(BaseModel):
    focus_skill: Optional[str]
    headline: str
    message: str
    recommended: list[RecommendedLesson]
    suggested_language: Optional[LanguageOut] = None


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
    liked_by_me: bool = False
    comments: list[CommentOut] = []


class CreatePostRequest(BaseModel):
    content: str = Field(min_length=1, max_length=1000)
    tag: str = "general"
    language_code: str = ""


class CreateCommentRequest(BaseModel):
    content: str = Field(min_length=1, max_length=500)


class LeaderboardEntry(BaseModel):
    rank: int
    user: PostAuthor
    xp: int
    streak: int
    is_me: bool = False
