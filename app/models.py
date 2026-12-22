"""Pydantic v2 request and response schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ArtifactCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(
        ...,
        min_length=1,
        max_length=128,
        pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._/-]{0,127}$",
        description="Container image or release artifact name.",
    )
    digest: str = Field(
        ...,
        pattern=r"^sha256:[a-f0-9]{64}$",
        description="Immutable SHA-256 OCI digest.",
    )
    environment: Literal["dev", "staging", "prod"] = Field(
        ...,
        description="Target deployment environment.",
    )
    signed: bool = Field(
        default=False,
        description="Whether the digest has a verified Cosign signature.",
    )


class ArtifactRecord(ArtifactCreate):
    id: str = Field(..., description="Unique UUID identifier.")
    created_at: datetime = Field(..., description="UTC creation timestamp.")


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app: str
    version: str
    git_sha: str
    environment: str
    canary_fault_build: bool


class ReadyResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    database: Literal["ok", "unavailable"]
