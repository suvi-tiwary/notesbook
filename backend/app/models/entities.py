from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class Notebook(Base):
    __tablename__ = "notebooks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    track: Mapped[str] = mapped_column(String(120), default="AKTU / B.Tech Semester Exam")
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    syllabi: Mapped[list[SyllabusDocument]] = relationship(
        back_populates="notebook", cascade="all, delete-orphan"
    )
    subjects: Mapped[list[Subject]] = relationship(
        back_populates="notebook",
        cascade="all, delete-orphan",
        order_by="Subject.sort_order",
    )
    pyqs: Mapped[list[PyqItem]] = relationship(
        back_populates="notebook", cascade="all, delete-orphan"
    )
    activities: Mapped[list[ActivityLog]] = relationship(
        back_populates="notebook", cascade="all, delete-orphan"
    )


class SyllabusDocument(Base):
    __tablename__ = "syllabus_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    notebook_id: Mapped[int] = mapped_column(ForeignKey("notebooks.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[str] = mapped_column(String(20), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    raw_text: Mapped[str] = mapped_column(Text, default="")
    warnings_json: Mapped[str] = mapped_column(Text, default="[]")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    notebook: Mapped[Notebook] = relationship(back_populates="syllabi")


class Subject(Base):
    __tablename__ = "subjects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    notebook_id: Mapped[int] = mapped_column(ForeignKey("notebooks.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    notebook: Mapped[Notebook] = relationship(back_populates="subjects")
    units: Mapped[list[Unit]] = relationship(
        back_populates="subject",
        cascade="all, delete-orphan",
        order_by="Unit.sort_order",
    )


class Unit(Base):
    __tablename__ = "units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    subject: Mapped[Subject] = relationship(back_populates="units")
    topics: Mapped[list[Topic]] = relationship(
        back_populates="unit",
        cascade="all, delete-orphan",
        order_by="Topic.sort_order",
    )


class Topic(Base):
    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    note_status: Mapped[str] = mapped_column(String(40), default="not_started")
    notes_json: Mapped[str] = mapped_column(Text, default="[]")
    markdown_content: Mapped[str] = mapped_column(Text, default="")
    generation_mode: Mapped[str] = mapped_column(String(120), default="")
    practice_json: Mapped[str] = mapped_column(Text, default="{}")
    revision_json: Mapped[str] = mapped_column(Text, default="{}")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    unit: Mapped[Unit] = relationship(back_populates="topics")


class PyqItem(Base):
    __tablename__ = "pyq_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    notebook_id: Mapped[int] = mapped_column(ForeignKey("notebooks.id", ondelete="CASCADE"))
    topic_id: Mapped[int | None] = mapped_column(
        ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    solution: Mapped[str] = mapped_column(Text, default="")
    year: Mapped[str] = mapped_column(String(40), default="Previous Exam")
    marks: Mapped[int] = mapped_column(Integer, default=10)
    source_type: Mapped[str] = mapped_column(String(40), default="uploaded_pyq")
    filename: Mapped[str] = mapped_column(String(255), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    notebook: Mapped[Notebook] = relationship(back_populates="pyqs")


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    notebook_id: Mapped[int] = mapped_column(ForeignKey("notebooks.id", ondelete="CASCADE"))
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    detail: Mapped[str] = mapped_column(String(300), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    notebook: Mapped[Notebook] = relationship(back_populates="activities")


class ProviderSetting(Base):
    __tablename__ = "provider_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider: Mapped[str] = mapped_column(String(40), default="ollama")
    ollama_base_url: Mapped[str] = mapped_column(String(255), default="http://localhost:11434")
    ollama_model: Mapped[str] = mapped_column(String(120), default="llama3.1:8b")
    groq_model: Mapped[str] = mapped_column(String(120), default="llama-3.3-70b-versatile")
    groq_api_key: Mapped[str] = mapped_column(Text, default="")
