#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_artigos_library.py

Constroi e atualiza a biblioteca local de artigos em `corpus/artigos_base/`
seguindo exatamente a arquitetura de `Artigos base`:
  corpus/artigos_base/
    all-papers/<YEAR Author - Title [doi_slug]>/
      <YEAR Author - Title [doi_slug]>.pdf
      content.md
      meta.yaml
      images/
    ABSTRACTS_INDEX.md
    PAPERS_INDEX.md

Modo opcional `--llm`: enriquece `meta.yaml` via LM Studio local
(`nvidia-nemotron-3.5-bolt-e4b-4gb` na porta 1235, max_chars=18000).
Sem `--llm`: extrai `content.md` completo via PyMuPDF e gera `meta.yaml`
deterministico com os metadados Crossref/OpenAlex do `_downloads_manifest.json`.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime
import json
import re
import shutil
import sys
import unicodedata
import urllib.request
from pathlib import Path

import pymupdf
import yaml

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent
LIBRARY_ROOT = ROOT / "corpus" / "artigos_base"
ALL_PAPERS = LIBRARY_ROOT / "all-papers"
DL_DIR = ALL_PAPERS / "_downloads_temp"
MANIFEST_PATH = LIBRARY_ROOT / "_downloads_manifest.json"
ABSTRACTS_OUT = LIBRARY_ROOT / "ABSTRACTS_INDEX.md"
PAPERS_OUT = LIBRARY_ROOT / "PAPERS_INDEX.md"

LM_URL = "http://127.0.0.1:1235/v1/chat/completions"
LM_MODEL = "nvidia-nemotron-3.5-bolt-e4b-4gb"
LM_MAX_CHARS = 18000

REF_HEADING_RE = re.compile(
    r"^\s{0,3}(?:#{1,3}\s*)?(?:references|bibliography|works\s+cited)\s*$",
    re.IGNORECASE | re.MULTILINE,
)


def slugify_safe(text: str, maxlen: int = 120) -> str:
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r'[\\/:*?"<>|]', "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > maxlen:
        text = text[:maxlen].rstrip()
    return text


def slug_doi(doi: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", doi)


def first_author_surname(authors: list[str]) -> str:
    if not authors:
        return "Unknown"
    first = authors[0].strip()
    parts = first.split()
    raw = parts[-1] if parts else "Unknown"
    raw = raw.replace("ł", "l").replace("Ł", "L").replace("ø", "o").replace("Ø", "O")
    ascii_txt = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9_-]", "", ascii_txt) or "Unknown"


def format_canonical(year: str, author: str, title: str, identifier: str) -> str:
    year = (year or "0000").strip()
    author = (author or "Unknown").strip()
    title = (title or "Untitled").strip()
    if len(title) > 75:
        title = title[:75].rstrip()
    name = f"{year} {author} - {title}"
    if identifier:
        name += f" [{identifier}]"
    return slugify_safe(name, maxlen=120)


def load_manifest() -> dict:
    if not MANIFEST_PATH.exists():
        return {}
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def find_manifest_entry(pdf_path: Path, manifest: dict) -> dict | None:
    stem = pdf_path.stem
    for doi, entry in manifest.items():
        if f"[{slug_doi(doi)}]" in stem:
            return entry
    m = re.search(r"\[([^\]]+)\]", stem)
    if m:
        id_slug = m.group(1)
        for doi, entry in manifest.items():
            if slug_doi(doi) == id_slug:
                return entry
    return None


def pdf_to_markdown(pdf_path: Path, title_hint: str) -> tuple[str, int]:
    doc = pymupdf.open(str(pdf_path))
    pages = len(doc)
    chunks = []
    if title_hint:
        chunks.append(f"# {title_hint}\n")
    for idx, page in enumerate(doc, 1):
        txt = page.get_text("text") or ""
        txt = txt.replace("\r\n", "\n")
        txt = re.sub(r"(\w)-\n(\w)", r"\1\2", txt)
        txt = re.sub(r"\n{3,}", "\n\n", txt).strip()
        if txt:
            chunks.append(f"<!-- page {idx} -->\n\n{txt}")
    doc.close()
    return "\n\n".join(chunks) + "\n", pages


def extract_abstract_from_text(text: str) -> str:
    m = re.search(
        r"(?:abstract|summary)\s*[:.\n\r—–-]?\s*(.{100,2000}?)(?:\n\s*\n|\n(?:keywords?|1\.?\s+intro|introduction))",
        text[:10000],
        re.IGNORECASE | re.DOTALL,
    )
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return ""


def extract_keywords_from_text(text: str) -> list[str]:
    m = re.search(
        r"(?:keywords?|index\s+terms?)\s*[:\n]\s*(.{8,350}?)(?:\n\s*\n|\n(?:1\.?\s+intro|introduction))",
        text[:12000],
        re.IGNORECASE | re.DOTALL,
    )
    if not m:
        return []
    raw = m.group(1).strip()
    return [k.strip(" .;•·") for k in re.split(r"[;,•·]", raw) if k.strip(" .;•·")][:10]


def count_references(text: str) -> int:
    ref_m = REF_HEADING_RE.search(text)
    if not ref_m:
        return 0
    tail = text[ref_m.end():]
    numbered = re.findall(r"(?m)^\s*(?:\[\d+\]|\d+\.)\s+\S", tail)
    if numbered:
        return len(numbered)
    lines = [ln for ln in tail.splitlines() if len(ln.strip()) > 35]
    return max(0, len(lines) // 2)


def enrich_with_lmstudio(content_text: str, meta: dict) -> dict:
    prompt_body = content_text[:LM_MAX_CHARS]
    prompt = (
        "Extract factual metadata from this scientific paper text as JSON with keys: "
        "main_thesis (string), methodology_approach (string), quantitative_results (list of strings), "
        "limitations (list of strings), does_not_claim (list of strings). "
        "Report ONLY facts present in the text; never invent values.\n\n"
        f"Title: {meta.get('title', '')}\n\n{prompt_body}"
    )
    payload = {
        "model": LM_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.1,
        "max_tokens": 1200,
        "repeat_penalty": 1.05,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        LM_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    msg = res["choices"][0]["message"]["content"]
    m = re.search(r"\{.*\}", msg, re.DOTALL)
    if m:
        return json.loads(m.group(0))
    return {}


def ingest_and_build(use_llm: bool = False) -> list[dict]:
    ALL_PAPERS.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()

    if DL_DIR.exists():
        for pdf_path in sorted(DL_DIR.glob("*.pdf")):
            entry = find_manifest_entry(pdf_path, manifest) or {}
            m = entry.get("meta") or {}
            doi = (m.get("doi") or "").strip()
            year = str(m.get("year") or "0000").strip()
            authors = m.get("authors") or []
            title = (m.get("title") or pdf_path.stem).strip()
            surname = first_author_surname(authors)
            ident = slug_doi(doi) if doi else ""

            folder_name = format_canonical(year, surname, title, ident)
            art_dir = ALL_PAPERS / folder_name
            art_dir.mkdir(parents=True, exist_ok=True)
            (art_dir / "images").mkdir(exist_ok=True)

            target_pdf = art_dir / f"{folder_name}.pdf"
            if not target_pdf.exists():
                shutil.copy2(pdf_path, target_pdf)

    records = []
    for art_dir in sorted(ALL_PAPERS.iterdir()):
        if not art_dir.is_dir() or art_dir.name.startswith("_"):
            continue
        pdfs = list(art_dir.glob("*.pdf"))
        if not pdfs:
            continue
        pdf_path = pdfs[0]
        entry = find_manifest_entry(pdf_path, manifest) or {}
        m_seed = entry.get("meta") or {}
        category = entry.get("category") or "general"

        content_path = art_dir / "content.md"
        if content_path.exists() and content_path.stat().st_size > 200:
            content_text = content_path.read_text(encoding="utf-8", errors="ignore")
            doc = pymupdf.open(str(pdf_path))
            pages = len(doc)
            doc.close()
        else:
            content_text, pages = pdf_to_markdown(pdf_path, m_seed.get("title") or art_dir.name)
            content_path.write_text(content_text, encoding="utf-8")

        abstract = (m_seed.get("abstract") or "").strip() or extract_abstract_from_text(content_text)
        keywords = extract_keywords_from_text(content_text)
        ref_count = count_references(content_text)
        doi = (m_seed.get("doi") or "").strip() or None
        pages_range = ""
        if m_seed.get("first_page") and m_seed.get("last_page"):
            pages_range = f"{m_seed['first_page']}--{m_seed['last_page']}"
        elif m_seed.get("first_page"):
            pages_range = str(m_seed["first_page"])

        meta = {
            "title": (m_seed.get("title") or art_dir.name)[:300],
            "authors": m_seed.get("authors") or [],
            "year": str(m_seed.get("year") or "0000"),
            "venue": m_seed.get("venue") or "",
            "volume": m_seed.get("volume") or "",
            "issue": m_seed.get("issue") or "",
            "pages_range": pages_range,
            "doi": doi,
            "identifier": slug_doi(doi) if doi else "",
            "category": category,
            "cites": m_seed.get("cites", 0),
            "abstract": abstract,
            "keywords": keywords,
            "pages": pages,
            "references_count": ref_count,
            "folder": art_dir.name,
            "pdf": pdf_path.name,
            "has_full_md": content_path.exists() and content_path.stat().st_size > 200,
            "extraction_ok": bool(content_text.strip()),
            "extraction_method": "pymupdf_full",
            "papers": [{"id": "mcdm-landfill", "relevance": category}],
            "generated": datetime.now().strftime("%Y-%m-%d"),
        }

        if use_llm:
            try:
                llm_extra = enrich_with_lmstudio(content_text, meta)
                if llm_extra:
                    meta["llm_enrichment"] = llm_extra
            except Exception as exc:
                meta["llm_error"] = str(exc)[:120]

        meta_path = art_dir / "meta.yaml"
        meta_path.write_text(
            yaml.dump(meta, allow_unicode=True, default_flow_style=False, sort_keys=False, width=120),
            encoding="utf-8",
        )
        records.append(meta)

    return records


def write_indexes(records: list[dict]) -> None:
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    # 1. ABSTRACTS_INDEX.md
    abs_lines = [
        "# Abstracts Index",
        "",
        f"Generated: {now_str} | {len(records)} papers",
        "",
        "---",
        "",
    ]
    for r in sorted(records, key=lambda x: (str(x.get("year", "0000")), x.get("folder", "")), reverse=True):
        yr = r.get("year") or "0000"
        title = r.get("title") or r.get("folder")
        auths = ", ".join((r.get("authors") or [])[:5]) or "Unknown"
        doi = r.get("doi") or "N/A"
        cat = r.get("category") or "general"
        abs_txt = (r.get("abstract") or "").strip()
        if len(abs_txt) > 500:
            abs_txt = abs_txt[:497].rstrip() + "..."
        abs_lines.extend([
            f"## {yr} — {title}",
            "",
            f"**Authors:** {auths} | **DOI:** `{doi}` | **Category:** `{cat}`",
            "",
            abs_txt or "_Abstract not extracted._",
            "",
            f"*Folder:* `{r['folder']}`",
            "",
            "---",
            "",
        ])
    ABSTRACTS_OUT.write_text("\n".join(abs_lines), encoding="utf-8")

    # 2. PAPERS_INDEX.md
    grouped = defaultdict(list)
    for r in records:
        grouped[r.get("category") or "general"].append(r)

    p_lines = [
        "# Papers Index (`mcdm-landfill`)",
        "",
        f"Generated: {now_str} | {len(records)} papers indexed across {len(grouped)} categories",
        "",
    ]
    for cat in sorted(grouped.keys()):
        p_lines.append(f"## {cat} ({len(grouped[cat])} papers)")
        p_lines.append("")
        p_lines.append("| Year | Authors | Title | Venue | DOI | Folder |")
        p_lines.append("|------|---------|-------|-------|-----|--------|")
        for r in sorted(grouped[cat], key=lambda x: str(x.get("year", "0000")), reverse=True):
            auth = ", ".join((r.get("authors") or [])[:2])
            if len(r.get("authors") or []) > 2:
                auth += " et al."
            title = str(r.get("title") or "").replace("|", "-")
            venue = str(r.get("venue") or "").replace("|", "-")
            doi = r.get("doi") or ""
            p_lines.append(f"| {r.get('year')} | {auth} | {title} | {venue} | `{doi}` | `{r['folder']}` |")
        p_lines.append("")
    PAPERS_OUT.write_text("\n".join(p_lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build local Artigos base library from downloaded OA PDFs.")
    parser.add_argument("--llm", action="store_true", help="Enrich meta.yaml using LM Studio on port 1235.")
    args = parser.parse_args()

    records = ingest_and_build(use_llm=args.llm)
    write_indexes(records)
    print(f"BIBLIOTECA CONSTRUÍDA: {len(records)} artigos em {ALL_PAPERS}")
    print(f"Índices gerados: {ABSTRACTS_OUT.name}, {PAPERS_OUT.name}")


if __name__ == "__main__":
    main()
