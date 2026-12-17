"""FastAPI WebSocket Live Classroom Signaling & Whiteboard Coordination Manager."""

from dataclasses import dataclass, field
from typing import Any

from fastapi import WebSocket


@dataclass
class LiveParticipant:
    peer_id: str
    role: str  # 'teacher' | 'student'
    user_id: int
    name: str
    ws: WebSocket
    hand_raised: bool = False
    mic_permitted: bool = False


class AcademyLiveClassroomHub:
    """In-memory signaling & whiteboard coordinator scoped per live class_id."""

    def __init__(self) -> None:
        self._rooms: dict[int, dict[str, LiveParticipant]] = {}
        self._whiteboard_strokes: dict[int, list[dict[str, Any]]] = {}

    def participant_count(self, class_id: int) -> int:
        return len(self._rooms.get(class_id, {}))

    def online_student_ids(self, class_id: int) -> list[int]:
        room = self._rooms.get(class_id, {})
        return [p.user_id for p in room.values() if p.role == "student"]

    def room_snapshot(self, class_id: int) -> dict[str, Any]:
        room = self._rooms.get(class_id, {})
        teachers = [p for p in room.values() if p.role == "teacher"]
        students = [
            {
                "peer_id": p.peer_id,
                "user_id": p.user_id,
                "name": p.name,
                "hand_raised": p.hand_raised,
                "mic_permitted": p.mic_permitted,
            }
            for p in room.values()
            if p.role == "student"
        ]
        return {
            "class_id": class_id,
            "participant_count": len(room),
            "teacher_online": len(teachers) > 0,
            "teacher_peer_id": teachers[0].peer_id if teachers else None,
            "students": students,
        }

    async def connect(self, class_id: int, participant: LiveParticipant) -> None:
        await participant.ws.accept()
        room = self._rooms.setdefault(class_id, {})
        room[participant.peer_id] = participant

        # Send initial room snapshot + existing whiteboard strokes to the newcomer
        await participant.ws.send_json({
            "type": "room_state",
            **self.room_snapshot(class_id),
            "whiteboard_strokes": self._whiteboard_strokes.get(class_id, []),
        })

        # Broadcast updated peer list & notify teacher when a student joins so WebRTC offer can begin
        await self.broadcast(
            class_id,
            {"type": "participants_updated", **self.room_snapshot(class_id)},
        )
        if participant.role == "student":
            await self.send_to_teachers(
                class_id,
                {"type": "peer_joined", "peer_id": participant.peer_id, "name": participant.name},
            )
        else:
            # Teacher just joined: notify all connected students so teacher receives peer list cleanly
            for st in list(room.values()):
                if st.role == "student":
                    await participant.ws.send_json({
                        "type": "peer_joined",
                        "peer_id": st.peer_id,
                        "name": st.name,
                    })

    async def disconnect(self, class_id: int, peer_id: str) -> None:
        room = self._rooms.get(class_id)
        if not room:
            return
        removed = room.pop(peer_id, None)
        if not room:
            self._rooms.pop(class_id, None)
        if removed:
            await self.broadcast(
                class_id,
                {
                    "type": "peer_left",
                    "peer_id": peer_id,
                    **self.room_snapshot(class_id),
                },
            )

    async def send_to_peer(self, class_id: int, target_peer_id: str, payload: dict[str, Any]) -> None:
        room = self._rooms.get(class_id, {})
        target = room.get(target_peer_id)
        if target:
            try:
                await target.ws.send_json(payload)
            except Exception:
                pass

    async def send_to_teachers(self, class_id: int, payload: dict[str, Any]) -> None:
        room = self._rooms.get(class_id, {})
        for p in list(room.values()):
            if p.role == "teacher":
                try:
                    await p.ws.send_json(payload)
                except Exception:
                    pass

    async def broadcast(self, class_id: int, payload: dict[str, Any], exclude_peer: str | None = None) -> None:
        room = self._rooms.get(class_id, {})
        for pid, p in list(room.items()):
            if exclude_peer and pid == exclude_peer:
                continue
            try:
                await p.ws.send_json(payload)
            except Exception:
                pass

    async def handle_message(self, class_id: int, sender: LiveParticipant, msg: dict[str, Any]) -> None:
        mtype = str(msg.get("type") or "")
        room = self._rooms.get(class_id, {})

        # WebRTC signaling strictly permitted only between teacher and students (no student->student bypass)
        if mtype in ("webrtc_offer", "webrtc_answer", "webrtc_ice"):
            target_id = str(msg.get("target_peer_id") or "")
            target = room.get(target_id)
            if not target:
                return
            if sender.role == "student" and target.role != "teacher":
                return
            await self.send_to_peer(
                class_id,
                target_id,
                {
                    "type": mtype,
                    "from_peer_id": sender.peer_id,
                    "from_role": sender.role,
                    "payload": msg.get("payload"),
                },
            )
            return

        # Shared Whiteboard (teacher-authored strokes broadcast live to students)
        if mtype == "wb_stroke" and sender.role == "teacher":
            stroke = msg.get("stroke")
            if isinstance(stroke, dict):
                buf = self._whiteboard_strokes.setdefault(class_id, [])
                buf.append(stroke)
                if len(buf) > 500:
                    del buf[0]
                await self.broadcast(class_id, {"type": "wb_stroke", "stroke": stroke}, exclude_peer=sender.peer_id)
            return

        if mtype == "wb_clear" and sender.role == "teacher":
            self._whiteboard_strokes[class_id] = []
            await self.broadcast(class_id, {"type": "wb_clear"}, exclude_peer=sender.peer_id)
            return

        # Student raises / lowers hand
        if mtype == "raise_hand" and sender.role == "student":
            sender.hand_raised = bool(msg.get("raised", True))
            await self.broadcast(class_id, {"type": "participants_updated", **self.room_snapshot(class_id)})
            return

        # Teacher grants or revokes student microphone permission
        if mtype == "set_mic_permission" and sender.role == "teacher":
            target_id = str(msg.get("target_peer_id") or "")
            allowed = bool(msg.get("allowed", False))
            target = room.get(target_id)
            if target and target.role == "student":
                target.mic_permitted = allowed
                await self.broadcast(class_id, {"type": "participants_updated", **self.room_snapshot(class_id)})
                await self.send_to_peer(class_id, target_id, {"type": "mic_permission", "allowed": allowed})
            return

        # Teacher broadcasts moderated question / live announcement
        if mtype == "doubts_refresh" and sender.role == "teacher":
            await self.broadcast(class_id, {"type": "doubts_refresh"})


academy_live_hub = AcademyLiveClassroomHub()
