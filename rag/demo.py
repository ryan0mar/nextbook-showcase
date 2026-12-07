"""
Demo: RAG og kvalitetssikring, slik det ble brukt i Nextbook.

    python -m rag.demo

1. Indekserer kildeteksten i examples/rag_kilde/ (syntetisk, skrevet for demoen).
2. Henter de mest relevante utdragene for et kapittel, slik chapter_generator gjorde.
3. Måler hvor godt et ekte lysbildesett fra november 2025 dekker kompetansemålene.

Kjører uten API-nøkler. Med GEMINI_API_KEY brukes Gemini-embeddings som i produksjon.
Med OPENAI_API_KEY kjøres også forbedringsrunden som fyller inn manglende nøkkelord.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .kompetansemaal_scorer import KOMPETANSEMAAL_MAT08_01, identify_relevant_kompetansemaal
from .kompetansemaal_validator import KompetansemaalValidator
from .rag_context import embedding_backend, index_book_text, retrieve_scored

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "examples" / "rag_kilde"
SLIDES = ROOT / "examples" / "kvalitetssjekk" / "likninger_2025-11-29.json"
COURSE = "MAT08-01"

console = Console()


def step_index() -> None:
    console.rule("[bold]1 · Indekser kildetekst")
    backend = embedding_backend()
    console.print(f"[dim]Embeddings: {backend}" + (" (lokal erstatning, ingen nøkkel satt)" if backend == "local" else "") + "[/dim]")
    for path in sorted(SOURCES.glob("kap*.md")):
        text = path.read_text(encoding="utf-8")
        new = index_book_text(COURSE, path.stem, text)
        console.print(f"  {path.name}: {len(text)} tegn → {new} nye biter")


def step_retrieve() -> None:
    console.rule("[bold]2 · Hent kontekst for ett kapittel")
    title, concepts = "Likninger", ["variabel", "balanse", "løse likning", "formel"]
    query = f"{title} {' '.join(concepts)}"  # samme oppskrift som chapter_generator.py
    console.print(f"Spørring: [cyan]{query}[/cyan]  ·  kapittelvekting: kap1_likninger")

    results = retrieve_scored(COURSE, query, chapter_key="kap1", max_results=4)
    table = Table(show_lines=True)
    table.add_column("Likhet", justify="right")
    table.add_column("Kapittel")
    table.add_column("Utdrag")
    for r in results:
        snippet = " ".join(r["text"].split())[:110] + "…"
        table.add_row(f"{r['score']:.2f}", r["chapter_key"], snippet)
    console.print(table)
    total = sum(len(p.read_text(encoding="utf-8")) for p in SOURCES.glob("kap*.md"))
    sent = sum(len(r["text"]) for r in results)
    console.print(f"[dim]Sendt til modellen: {sent} av {total} tegn. Resten av kildeteksten forlater ikke maskinen.[/dim]")


def step_quality() -> None:
    console.rule("[bold]3 · Kvalitetssjekk mot kompetansemål")
    slides = json.loads(SLIDES.read_text(encoding="utf-8"))
    km_ids = sorted(identify_relevant_kompetansemaal("Tall og algebra", "Likninger"))
    required = {k: KOMPETANSEMAAL_MAT08_01[k]["keywords"] for k in km_ids}
    console.print(f"Lysbildesett: {SLIDES.name} ({len(slides['slides'])} lysbilder)")
    console.print(f"Relevante kompetansemål: {', '.join(km_ids)}")

    validator = KompetansemaalValidator()
    missing, coverage = validator.check_coverage(slides, required)

    table = Table()
    table.add_column("Mål")
    table.add_column("Kompetansemål (forkortet)")
    table.add_column("Mangler")
    for k in km_ids:
        table.add_row(k, KOMPETANSEMAAL_MAT08_01[k]["text"][:60] + "…", ", ".join(missing.get(k, [])) or "–")
    console.print(table)

    target = 0.80
    colour = "green" if coverage >= target else "yellow"
    console.print(f"Dekning: [{colour}]{coverage:.0%}[/{colour}] (mål: {target:.0%})")
    if coverage >= target:
        return
    if os.getenv("OPENAI_API_KEY"):
        console.print("Kjører forbedringsrunden (pass 2) …")
        _, before, after = validator.validate_and_improve(slides, required, "Matematikk 1P · Likninger", target)
        console.print(f"Dekning: {before:.0%} → {after:.0%}")
    else:
        console.print(
            "[dim]Under målet. I pipelinen ble lysbildene nå sendt tilbake til modellen med de manglende "
            "nøkkelordene (pass 2). Sett OPENAI_API_KEY for å kjøre det.[/dim]"
        )


def main() -> None:
    console.print(Panel.fit("Nextbook · RAG og kvalitetssikring", style="bold blue"))
    step_index()
    step_retrieve()
    step_quality()


if __name__ == "__main__":
    main()
