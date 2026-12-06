from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


TopicCategory = Literal[
    "conceptual",
    "architectural",
    "procedural",
    "practical",
    "algorithmic",
    "mathematical",
]


class AnalyzedTopic(BaseModel):
    title: str
    subtopics: list[str] = Field(default_factory=list)
    terminology: list[str] = Field(default_factory=list)
    prerequisites: list[str] = Field(default_factory=list)
    relationships: list[str] = Field(default_factory=list)


class AnalyzedUnit(BaseModel):
    title: str
    topics: list[AnalyzedTopic] = Field(default_factory=list)


class SyllabusAnalysis(BaseModel):
    subject: str
    semester: str = "Sem 5"
    course_info: str = ""
    units: list[AnalyzedUnit] = Field(default_factory=list)


class PlannedSection(BaseModel):
    heading: str
    purpose: str
    key_points: list[str] = Field(default_factory=list)
    include_table: bool = False
    include_code: bool = False
    include_math: bool = False


class TopicPlan(BaseModel):
    topic_title: str
    category: TopicCategory = "conceptual"
    learning_goal: str = ""
    sections: list[PlannedSection] = Field(default_factory=list)
    needs_visual: bool = False
    visual_type: Literal["flowchart", "architecture", "er", "sequence", "svg", "none"] = "none"
    visual_purpose: str = ""
    key_terms_to_cover: list[str] = Field(default_factory=list)
    reasoning: str = ""


class VisualArtifact(BaseModel):
    needed: bool = False
    format: Literal["mermaid", "svg", "none"] = "none"
    title: str = ""
    diagram_type: str = ""
    code: str = ""
    explanation: str = ""
    valid: bool = True
    validation_notes: list[str] = Field(default_factory=list)


class StudentNotesAnalysis(BaseModel):
    has_student_notes: bool = False
    preserved_original: str = ""
    missing_concepts: list[str] = Field(default_factory=list)
    discrepancies: list[str] = Field(default_factory=list)
    enhancement_markdown: str = ""


class QualityEvaluation(BaseModel):
    overall_score: float = 0.0
    passed: bool = False
    syllabus_coverage_score: float = 0.0
    depth_score: float = 0.0
    technical_correctness_score: float = 0.0
    continuity_score: float = 0.0
    example_relevance_score: float = 0.0
    diagram_valid: bool = True
    critical_errors: list[str] = Field(default_factory=list)
    missing_topics: list[str] = Field(default_factory=list)
    shallow_sections: list[str] = Field(default_factory=list)
    repetition_detected: bool = False
    improvement_actions: list[str] = Field(default_factory=list)
    summary: str = ""
