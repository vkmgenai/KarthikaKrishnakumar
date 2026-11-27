"""Candidate lessons playbook. Human review required; only accepted lessons are retrievable."""
from __future__ import annotations
import json
import sqlite3
from datetime import datetime, timezone
import threading
import uuid

class LessonStore:
    def __init__(self,path="aegistrade_lessons.sqlite"):
        # FastAPI runs synchronous endpoints in a worker-thread pool.  The
        # store is process-local, so permit the connection to follow those
        # calls and serialize access explicitly instead of relying on
        # SQLite's creator-thread restriction.
        self._lock=threading.RLock()
        self.conn=sqlite3.connect(str(path),check_same_thread=False)
        with self._lock:
            self.conn.execute("CREATE TABLE IF NOT EXISTS lessons (id TEXT PRIMARY KEY, topic TEXT, text TEXT, condition TEXT, status TEXT, reviewer_reason TEXT, created TEXT)")
            self.conn.commit()

    def propose(self,topic:str,text:str,applies_when:str) -> str:
        lesson_id=uuid.uuid4().hex[:12]
        with self._lock:
            self.conn.execute("INSERT INTO lessons VALUES(?,?,?,?,?,?,?)",
                              (lesson_id,topic,text,applies_when,"PENDING","",datetime.now(timezone.utc).isoformat()))
            self.conn.commit()
        return lesson_id

    def review(self,lesson_id:str,decision:str,reason:str):
        if decision not in {"ACCEPT","REJECT"}:
            raise ValueError("Decision must be ACCEPT/REJECT")
        if not reason.strip():
            raise ValueError("Human reviewer must provide a reason")
        status="ACCEPTED" if decision=="ACCEPT" else "REJECTED"
        with self._lock:
            cur=self.conn.execute("UPDATE lessons SET status=?, reviewer_reason=? WHERE id=? AND status='PENDING'",
                                  (status,reason,lesson_id))
            self.conn.commit()
        if cur.rowcount!=1:
            raise ValueError("Lesson missing or has already been reviewed")

    def accepted(self,topic:str) -> list[dict]:
        with self._lock:
            rows=self.conn.execute("SELECT id,topic,text,condition,reviewer_reason FROM lessons WHERE topic=? AND status='ACCEPTED'",(topic,)).fetchall()
        return [{"id":r[0],"topic":r[1],"text":r[2],"applies_when":r[3],"reviewer_reason":r[4]} for r in rows]

    def all_lessons(self):
        with self._lock:
            return self.conn.execute("SELECT id,topic,text,condition,status,reviewer_reason FROM lessons ORDER BY created").fetchall()
