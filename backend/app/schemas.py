"""Pydantic request/response schemas for the HTTP API."""
from datetime import datetime

from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ParagraphOut(BaseModel):
    index: int
    page: int
    text: str


class DocumentSummary(BaseModel):
    id: int
    original_filename: str
    file_type: str
    size_bytes: int
    page_count: int
    word_count: int
    status: str
    ai_proofreading: bool
    ai_text_share: float | None = None  # 0..1, None when detection unavailable
    created_at: datetime


class DocumentDetail(DocumentSummary):
    error_message: str | None
    paragraphs: list[ParagraphOut]
    analysis: dict | None


class RewriteRequest(BaseModel):
    paragraph_index: int = Field(ge=0)
    start: int = Field(ge=0)  # character offsets of the passage inside the paragraph
    end: int = Field(gt=0)
    goal: Literal["clearer", "concise", "professional", "natural"]


class RewriteOption(BaseModel):
    text: str
    explanation: str


class RewriteResponse(BaseModel):
    original: str
    goal: str
    rewrites: list[RewriteOption]
