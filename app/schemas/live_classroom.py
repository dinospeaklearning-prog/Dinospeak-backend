"""Pydantic schemas for Step 5 Live Classroom (serverless-safe WebRTC signaling, participants, chat, raise-hand)."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class LiveParticipantOut(BaseModel):
    peer_id: str
    role: str
    user_id: int
    display_name: str
    is_online: bool = True
    hand_raised: bool = False
    mic_permitted: bool = False
    is_muted_by_teacher: bool = False
    total_xp: int = 0
    rank: int = 1
    joined_at: datetime


class LiveChatMessageOut(BaseModel):
    id: int
    sender_role: str
    sender_user_id: int
    sender_name: str
    message_text: str
    is_pinned: bool = False
    is_deleted: bool = False
    created_at: datetime


class LiveSignalOut(BaseModel):
    id: int
    from_peer_id: str
    to_peer_id: str
    signal_type: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class LiveSessionInfoOut(BaseModel):
    id: int
    class_id: int
    class_title: str
    subject: str
    class_level: int
    class_label: str
    is_course_batch_class: bool = False
    course_name: str = ""
    batch_name: str = ""
    batch_code: str = ""
    assigned_count: int = 0
    board: str
    chapter: str = ""
    topic: str = ""
    teacher_id: int | None = None
    teacher_name: str
    teacher_photo_url: str | None = None
    teacher_peer_id: str
    status: str  # live | ended | cancelled | scheduled
    actual_started_at: datetime
    actual_ended_at: datetime | None = None
    ended_by_role: str | None = None
    end_reason: str = ""
    elapsed_seconds: int = 0
    camera_active: bool = False
    mic_active: bool = False
    screen_sharing_active: bool = False
    max_live_capacity: int = 12
    participant_count: int = 0
    teacher_online: bool = True


class LiveSyncResponse(BaseModel):
    session: LiveSessionInfoOut
    self_peer_id: str
    self_mic_permitted: bool = False
    self_muted_by_teacher: bool = False
    self_hand_raised: bool = False
    self_removed: bool = False
    participants: list[LiveParticipantOut] = Field(default_factory=list)
    messages: list[LiveChatMessageOut] = Field(default_factory=list)
    signals: list[LiveSignalOut] = Field(default_factory=list)
    last_signal_id: int = 0
    last_chat_id: int = 0
    live_quiz: Any | None = None


class TeacherStartLiveRequest(BaseModel):
    camera_active: bool = False
    mic_active: bool = False


class TeacherLiveSyncRequest(BaseModel):
    last_signal_id: int = Field(default=0, ge=0)
    last_chat_id: int = Field(default=0, ge=0)
    camera_active: bool | None = None
    mic_active: bool | None = None
    screen_sharing_active: bool | None = None


class StudentLiveSyncRequest(BaseModel):
    last_signal_id: int = Field(default=0, ge=0)
    last_chat_id: int = Field(default=0, ge=0)


class LiveSignalSendRequest(BaseModel):
    to_peer_id: str = Field(..., min_length=2, max_length=64)
    signal_type: Literal["webrtc_offer", "webrtc_answer", "webrtc_ice", "webrtc_need_offer"]
    payload: dict[str, Any] = Field(default_factory=dict)


class LiveChatSendRequest(BaseModel):
    message_text: str = Field(..., min_length=1, max_length=500)

    @field_validator("message_text")
    @classmethod
    def _sanitize_msg(cls, v: str) -> str:
        # Strip angle brackets / control chars to prevent injection/XSS while keeping clean text
        cleaned = " ".join(v.replace("<", "").replace(">", "").strip().split())
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned


class LiveChatModerateRequest(BaseModel):
    action: Literal["delete", "pin", "unpin"]


class LiveRaiseHandRequest(BaseModel):
    raised: bool = True


class TeacherParticipantActionRequest(BaseModel):
    action: Literal[
        "acknowledge_hand",
        "dismiss_hand",
        "allow_mic",
        "revoke_mic",
        "mute",
        "mute_all",
        "remove",
    ]


class EndLiveClassRequest(BaseModel):
    reason: str = Field(default="Ended cleanly by teacher", max_length=255)


class StudentWaitingRoomOut(BaseModel):
    class_id: int
    title: str
    tamil_title: str = ""
    class_level: int
    class_label: str
    is_course_batch_class: bool = False
    course_name: str = ""
    batch_name: str = ""
    batch_code: str = ""
    assigned_count: int = 0
    subject: str
    board: str
    chapter: str = ""
    topic: str = ""
    teacher_name: str
    teacher_photo_url: str | None = None
    scheduled_date_ist: str = ""
    start_time_ist: str = ""
    end_time_ist: str = ""
    duration_minutes: int = 45
    status: str  # scheduled | live | ended | cancelled
    live_started: bool = False
    can_join: bool = False
    is_unlocked: bool = False
    required_xp: int = 0
    participant_count: int = 0
    max_live_capacity: int = 12
    actual_started_at: datetime | None = None
    actual_ended_at: datetime | None = None
    end_reason: str = ""
    join_blocked_reason: str | None = None


class AdminLiveMonitorClassItem(BaseModel):
    class_id: int
    code: str
    title: str
    class_level: int
    class_label: str
    subject: str
    board: str
    chapter: str = ""
    topic: str = ""
    teacher_id: int | None = None
    teacher_code: str = ""
    teacher_name: str = ""
    teacher_photo_url: str | None = None
    status: str
    display_status: str = ""
    scheduled_date_ist: str = ""
    start_time_ist: str = ""
    end_time_ist: str = ""
    duration_minutes: int = 45
    actual_started_at: datetime | None = None
    actual_ended_at: datetime | None = None
    participant_count: int = 0
    max_live_capacity: int = 12
    session_id: int | None = None


class AdminLiveOverviewOut(BaseModel):
    live_now: list[AdminLiveMonitorClassItem] = Field(default_factory=list)
    todays: list[AdminLiveMonitorClassItem] = Field(default_factory=list)
    upcoming: list[AdminLiveMonitorClassItem] = Field(default_factory=list)
    completed: list[AdminLiveMonitorClassItem] = Field(default_factory=list)
    cancelled: list[AdminLiveMonitorClassItem] = Field(default_factory=list)


class AdminLiveMonitorDetailOut(BaseModel):
    item: AdminLiveMonitorClassItem
    participants: list[LiveParticipantOut] = Field(default_factory=list)
    recent_messages: list[LiveChatMessageOut] = Field(default_factory=list)
    note: str = "Read-only authorized classroom monitoring (no hidden student camera/mic access)."
