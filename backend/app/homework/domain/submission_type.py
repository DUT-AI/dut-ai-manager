"""Submission type enum shared by the homework submission sub-domain."""

from __future__ import annotations

from enum import StrEnum

__all__ = ["SubmissionType"]


class SubmissionType(StrEnum):
    CODING = "CODING"
    GAME = "GAME"
