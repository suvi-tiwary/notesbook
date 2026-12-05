from __future__ import annotations

from pydantic import BaseModel, Field


class NotebookCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    track: str = Field(default="AKTU / B.Tech Semester Exam", max_length=120)
    description: str = ""
    initial_subject: str = ""


class NotebookUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    track: str | None = Field(default=None, max_length=120)
    description: str | None = None


class ManualSyllabusRequest(BaseModel):
    subject_title: str = Field(..., min_length=1, max_length=200)
    raw_text: str = Field(..., min_length=1)


class SubjectCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)


class UnitCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=220)


class TopicCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=240)


class TitleUpdate(BaseModel):
    title: str = Field(..., min_length=1, max_length=240)


class NoteSectionUpdate(BaseModel):
    key: str
    title: str
    content: str
    user_edited: bool = True


class TopicNotesSaveRequest(BaseModel):
    sections: list[NoteSectionUpdate]


class SectionRegenerateRequest(BaseModel):
    action: str = Field(
        default="refresh",
        pattern="^(simpler|more_examples|expand|regenerate_diagram|refresh)$",
    )


class PyqCreateRequest(BaseModel):
    question: str = Field(..., min_length=5)
    year: str = "Previous Exam"
    marks: int = 10
    topic_id: int | None = None


class ProviderSettingUpdate(BaseModel):
    provider: str = Field(..., pattern="^(ollama|groq)$")
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    groq_model: str = "llama-3.3-70b-versatile"
    groq_api_key: str = ""
