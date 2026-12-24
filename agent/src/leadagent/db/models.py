"""Database schema (see docs/07, section 7.8)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from leadagent.timeutil import utcnow


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: sa.JSON, list[Any]: sa.JSON}


class Contact(Base):
    __tablename__ = "contact"
    __table_args__ = (sa.UniqueConstraint("channel", "external_chat_id", name="uq_contact_channel_chat"),)

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    channel: Mapped[str] = mapped_column(sa.String(20))
    external_chat_id: Mapped[str] = mapped_column(sa.String(64))
    phone: Mapped[str | None] = mapped_column(sa.String(20))
    name: Mapped[str | None] = mapped_column(sa.String(120))
    language: Mapped[str] = mapped_column(sa.String(5), default="ru")
    created_at: Mapped[datetime] = mapped_column(sa.DateTime, default=utcnow)

    conversations: Mapped[list[Conversation]] = relationship(back_populates="contact")


class Conversation(Base):
    __tablename__ = "conversation"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    contact_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("contact.id", ondelete="CASCADE"), index=True)
    state: Mapped[str] = mapped_column(sa.String(20), default="New", index=True)
    state_version: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=1)
    auto_reply: Mapped[bool] = mapped_column(sa.Boolean, default=True)
    misunderstandings: Mapped[int] = mapped_column(sa.Integer, default=0)
    invalid_outputs: Mapped[int] = mapped_column(sa.Integer, default=0)
    last_inbound_at: Mapped[datetime | None] = mapped_column(sa.DateTime)
    followup_sent_at: Mapped[datetime | None] = mapped_column(sa.DateTime)
    started_at: Mapped[datetime] = mapped_column(sa.DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime, default=utcnow, onupdate=utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(sa.DateTime)

    contact: Mapped[Contact] = relationship(back_populates="conversations")
    lead: Mapped[Lead | None] = relationship(back_populates="conversation", uselist=False)

    __mapper_args__ = {"version_id_col": state_version}


class Message(Base):
    __tablename__ = "message"
    __table_args__ = (sa.UniqueConstraint("channel", "channel_message_id", name="uq_message_channel_id"),)

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("conversation.id", ondelete="CASCADE"), index=True
    )
    channel: Mapped[str] = mapped_column(sa.String(20))
    direction: Mapped[str] = mapped_column(sa.String(3))  # "in" | "out"
    kind: Mapped[str] = mapped_column(sa.String(16), default="text")
    channel_message_id: Mapped[str | None] = mapped_column(sa.String(128))
    body: Mapped[str] = mapped_column(sa.Text, default="")
    created_at: Mapped[datetime] = mapped_column(sa.DateTime, default=utcnow, index=True)
    processed_at: Mapped[datetime | None] = mapped_column(sa.DateTime)


class Lead(Base):
    __tablename__ = "lead"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("conversation.id", ondelete="CASCADE"), unique=True
    )
    fields: Mapped[dict[str, Any]] = mapped_column(sa.JSON, default=dict)
    qualification: Mapped[str] = mapped_column(sa.String(5), default="COLD")
    llm_qualification: Mapped[str | None] = mapped_column(sa.String(5))
    confidence: Mapped[float] = mapped_column(sa.Float, default=0.0)
    missing_fields: Mapped[list[Any]] = mapped_column(sa.JSON, default=list)
    summary: Mapped[str] = mapped_column(sa.Text, default="")
    schema_version: Mapped[int] = mapped_column(sa.Integer, default=1)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime, default=utcnow, onupdate=utcnow)

    conversation: Mapped[Conversation] = relationship(back_populates="lead")


class Handoff(Base):
    __tablename__ = "handoff"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("conversation.id", ondelete="CASCADE"), index=True
    )
    reason: Mapped[str] = mapped_column(sa.String(40))
    created_at: Mapped[datetime] = mapped_column(sa.DateTime, default=utcnow)
    released_at: Mapped[datetime | None] = mapped_column(sa.DateTime)


class CrmSync(Base):
    __tablename__ = "crm_sync"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    lead_id: Mapped[uuid.UUID] = mapped_column(sa.ForeignKey("lead.id", ondelete="CASCADE"), unique=True)
    crm: Mapped[str] = mapped_column(sa.String(20))
    crm_lead_id: Mapped[str | None] = mapped_column(sa.String(40))
    status: Mapped[str] = mapped_column(sa.String(10), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(sa.Integer, default=0)
    last_error: Mapped[str | None] = mapped_column(sa.Text)
    synced_at: Mapped[datetime | None] = mapped_column(sa.DateTime)
    # The CRM card after the agent's last write; a difference means that a person has changed it.
    fingerprint: Mapped[str | None] = mapped_column(sa.String(64))
    # Why the manager must be told ("started", "done", a handoff reason); empty once the note is sent.
    note: Mapped[str | None] = mapped_column(sa.String(40))
    next_try_at: Mapped[datetime | None] = mapped_column(sa.DateTime)


class ManagerNote(Base):
    """A note to the managers that Telegram has not taken yet, or that waits for the working hours."""

    __tablename__ = "manager_note"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    text: Mapped[str] = mapped_column(sa.Text)
    working_hours: Mapped[bool] = mapped_column(sa.Boolean, default=False)
    attempts: Mapped[int] = mapped_column(sa.Integer, default=0)
    next_try_at: Mapped[datetime] = mapped_column(sa.DateTime, default=utcnow)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime, default=utcnow)


class LlmTrace(Base):
    __tablename__ = "llm_trace"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        sa.ForeignKey("conversation.id", ondelete="CASCADE"), index=True
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(sa.ForeignKey("message.id", ondelete="SET NULL"))
    model_name: Mapped[str] = mapped_column(sa.String(80))
    model_digest: Mapped[str | None] = mapped_column(sa.String(80))
    prompt_version: Mapped[str] = mapped_column(sa.String(20))
    retrieved_chunk_ids: Mapped[list[Any]] = mapped_column(sa.JSON, default=list)
    raw_output: Mapped[str] = mapped_column(sa.Text, default="")
    schema_valid: Mapped[bool] = mapped_column(sa.Boolean, default=False)
    attempts: Mapped[int] = mapped_column(sa.Integer, default=1)
    flags: Mapped[list[Any]] = mapped_column(sa.JSON, default=list)
    latency_ms: Mapped[int] = mapped_column(sa.Integer, default=0)
    tokens_in: Mapped[int] = mapped_column(sa.Integer, default=0)
    tokens_out: Mapped[int] = mapped_column(sa.Integer, default=0)
    error: Mapped[str | None] = mapped_column(sa.Text)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime, default=utcnow, index=True)


class KbDocument(Base):
    __tablename__ = "kb_document"

    id: Mapped[uuid.UUID] = mapped_column(sa.Uuid, primary_key=True, default=uuid.uuid4)
    source: Mapped[str] = mapped_column(sa.String(200))
    version: Mapped[str] = mapped_column(sa.String(40))
    checksum: Mapped[str] = mapped_column(sa.String(64))
    collection: Mapped[str] = mapped_column(sa.String(80))
    chunks: Mapped[int] = mapped_column(sa.Integer, default=0)
    loaded_at: Mapped[datetime] = mapped_column(sa.DateTime, default=utcnow)
