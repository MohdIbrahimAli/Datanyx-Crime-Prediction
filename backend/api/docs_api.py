"""Document routes: ADRs, the plan and reports, read from disk at request time."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException

from backend.constants import ROOT
from backend.database.schemas import DocDetail, DocItem

router = APIRouter()


def _sources() -> list[tuple[str, Path]]:
    """(kind, path) of every document, in display order."""
    out: list[tuple[str, Path]] = []
    plan = ROOT / "docs" / "PLAN.md"
    if plan.is_file():
        out.append(("plan", plan))
    out += [("adr", p) for p in sorted((ROOT / "docs" / "adr").glob("*.md"))]
    report = ROOT / "reports" / "data_cleaning_report.md"
    if report.is_file():
        out.append(("report", report))
    out += [("report", p) for p in sorted((ROOT / "crime_classification_outputs" / "reports").glob("*.md"))]
    return out


def _title(path: Path, text: str) -> str:
    """First markdown heading, else the humanised file name."""
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return path.stem.replace("_", " ").replace("-", " ").capitalize()


def _docs() -> dict[str, tuple[str, Path]]:
    """slug -> (kind, path)."""
    return {p.stem: (kind, p) for kind, p in _sources()}


@router.get("/docs", response_model=list[DocItem])
def list_docs() -> list[DocItem]:
    """Available documents."""
    items = []
    for slug, (kind, path) in _docs().items():
        text = path.read_text(encoding="utf-8")
        items.append(DocItem(slug=slug, title=_title(path, text), kind=kind))
    return items


@router.get("/docs/{slug}", response_model=DocDetail)
def get_doc(slug: str) -> DocDetail:
    """One document with its markdown."""
    found = _docs().get(slug)
    if found is None:
        raise HTTPException(404, "Document not found")
    kind, path = found
    text = path.read_text(encoding="utf-8")
    return DocDetail(slug=slug, title=_title(path, text), kind=kind, markdown=text)
