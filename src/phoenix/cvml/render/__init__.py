"""Compiler back ends: Tailored profile -> Document -> PDF / DOCX / JSON."""
from __future__ import annotations

from .docx_out import render_docx
from .json_out import profile_json, visible_json
from .model import Document, build_document
from .pdf import FitResult, fit_pdf, render_pdf

__all__ = ["build_document", "Document", "render_pdf", "fit_pdf", "FitResult", "render_docx", "profile_json", "visible_json"]
