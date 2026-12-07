"""
Kompetansemål Alignment Scorer for Braintrust.

This scorer checks if generated content aligns with UDIR kompetansemål.
"""

import json
from pathlib import Path
from typing import Dict, List, Any


# Kompetansemål for MAT08-01 (Matematikk 1P)
# Source: config/course_contexts/MAT08-01_context.md
KOMPETANSEMAAL_MAT08_01 = {
    "km1": {
        "text": "Lese, hente ut og vurdere matematikk i tekster om situasjoner fra lokalmiljøet, gjøre beregninger knyttet til dette og presentere og argumentere for resultatene.",
        "keywords": ["lese", "tekst", "lokalmiljø", "samfunn", "beregning", "presentere", "argumentere", "virkelige situasjoner"],
        "weight": 1.8  # Samfunnsliv/arbeidsliv er sentralt i 1P
    },
    "km2": {
        "text": "Utforske hvordan ulike premisser vil kunne påvirke hvordan matematiske problemer fra samfunnsliv og arbeidsliv løses.",
        "keywords": ["utforske", "premisser", "samfunnsliv", "arbeidsliv", "påvirke", "løsning", "variabler"],
        "weight": 1.8  # Samfunnsliv/arbeidsliv er sentralt i 1P
    },
    "km3": {
        "text": "Modellere situasjoner knyttet til temaer fra samfunnsliv og arbeidsliv, presentere og argumentere for resultatene og for når modellene er gyldige.",
        "keywords": ["modellere", "samfunn", "arbeidsliv", "argumentere", "gyldighet", "når er modellen gyldig"],
        "weight": 1.8  # Modellering er kjernekompetanse
    },
    "km4": {
        "text": "Identifisere variable størrelser i ulike situasjoner og bruke dem til utforsking og generalisering.",
        "keywords": ["identifisere", "variable", "størrelser", "utforsking", "generalisering", "mønster"],
        "weight": 1.5  # Algebra og generalisering er viktig
    },
    "km5": {
        "text": "Tolke og bruke formler som gjelder samfunnsliv og arbeidsliv.",
        "keywords": ["tolke", "formel", "bruke", "samfunn", "arbeidsliv", "anvendelse"],
        "weight": 1.8  # Formler i samfunnsliv er sentralt
    },
    "km6": {
        "text": "Bruke prosent, prosentpoeng, promille og vekstfaktor i utregninger og presentere og begrunne løsninger.",
        "keywords": ["prosent", "prosentpoeng", "promille", "vekstfaktor", "beregning", "begrunne"],
        "weight": 2.0  # HØYESTE prioritet - 40% av eksamen
    },
    "km7": {
        "text": "Utforske, beskrive og bruke begrepene proporsjonalitet og omvendt proporsjonalitet.",
        "keywords": ["proporsjonalitet", "omvendt proporsjonalitet", "forhold", "proporsjonale størrelser"],
        "weight": 1.5  # Viktig for funksjonsbegrepet
    },
    "km8": {
        "text": "Tolke og bruke sammensatte måleenheter i praktiske sammenhenger og velge egnet måleenhet.",
        "keywords": ["måleenhet", "enhet", "omregning", "sammensatt", "praktisk"],
        "weight": 1.0  # Mindre fokus på eksamen
    },
    "km9": {
        "text": "Tolke og bruke funksjoner i matematisk modellering og problemløsing.",
        "keywords": ["funksjon", "modellering", "problemløsing", "graf", "funksjonsuttrykk"],
        "weight": 2.0  # HØYESTE prioritet - 30% av eksamen
    },
    "km10": {
        "text": "Planlegge, utføre og presentere selvstendig arbeid knyttet til modellering og funksjoner innenfor samfunnsfaglige temaer.",
        "keywords": ["planlegge", "selvstendig arbeid", "prosjekt", "samfunnsfag", "presentere"],
        "weight": 1.0  # Vanskelig å evaluere i slides
    },
    "km11": {
        "text": "Bruke digitale verktøy i utforsking og problemløsing knyttet til egenskaper ved funksjoner, og diskutere løsningene.",
        "keywords": ["digitale verktøy", "geogebra", "desmos", "python", "programmering", "regneark"],
        "weight": 1.5  # Økende fokus på eksamen
    },
    "km12": {
        "text": "Tolke og regne med rotuttrykk, potenser og tall på standardform.",
        "keywords": ["rotuttrykk", "kvadratrot", "potens", "standardform", "tierpotens"],
        "weight": 1.5  # Grunnleggende ferdigheter
    }
}

# ADJUSTED WEIGHTS RATIONALE:
# 2.0: km6 (prosent - 40% av eksamen), km9 (funksjoner - 30% av eksamen)
# 1.8: km1, km2, km3, km5 (samfunnsliv/arbeidsliv - sentralt i 1P)
# 1.5: km4, km7, km11, km12 (viktige kjerneferdigheter)
# 1.0: km8, km10 (mindre fokus / vanskelig å evaluere)


# Topic-specific kompetansemål mapping
TOPIC_TO_KOMPETANSEMAAL = {
    "prosent": ["km6"],
    "prosentregning": ["km6", "km1"],
    "vekst": ["km6", "km9"],
    "funksjoner": ["km9", "km11"],
    "lineære funksjoner": ["km9", "km11"],
    "modellering": ["km3", "km9"],
    "proporsjonalitet": ["km7"],
    "omvendt proporsjonalitet": ["km7"],
    "potenser": ["km12"],
    "rotuttrykk": ["km12"],
    "standardform": ["km12"],
    "måleenheter": ["km8"],
    "formler": ["km5"],
    "algebra": ["km4", "km5"],
    "likninger": ["km4", "km5"],
    "programmering": ["km11"],
    "python": ["km11"],
    "regneark": ["km11"],
    "statistikk": ["km1", "km3"],
    "samfunn": ["km1", "km2", "km3"],
    "arbeidsliv": ["km2", "km3", "km5"]
}


def extract_content_text(content: Any) -> str:
    """Extract all text content from slides/quiz/flashcards for analysis."""
    text_parts = []
    
    if isinstance(content, dict):
        # Slides
        if "slides" in content:
            for slide in content["slides"]:
                text_parts.append(slide.get("title", ""))
                text_parts.extend(slide.get("bullets", []))
                text_parts.append(slide.get("audio_transcript", ""))
        
        # Quiz
        if "questions" in content:
            for q in content["questions"]:
                text_parts.append(q.get("question", ""))
                text_parts.append(q.get("explanation", ""))
        
        # Flashcards
        if "flashcards" in content:
            for card in content["flashcards"]:
                text_parts.append(card.get("front", ""))
                text_parts.append(card.get("back", ""))
        
        # Oppsummering (markdown)
        if "content" in content:
            text_parts.append(content["content"])
    
    elif isinstance(content, str):
        # Plain text (oppsummering.md)
        text_parts.append(content)
    
    return " ".join(text_parts).lower()


def identify_relevant_kompetansemaal(module_name: str, submodule_name: str) -> List[str]:
    """
    Identify which kompetansemål are relevant for this module/submodule.
    
    Based on module and submodule names, we determine which kompetansemål
    should be covered.
    """
    relevant_km = set()
    
    # Check module and submodule names against topic mapping
    topics_to_check = [module_name.lower(), submodule_name.lower()]
    
    for topic_text in topics_to_check:
        for topic_key, km_ids in TOPIC_TO_KOMPETANSEMAAL.items():
            if topic_key in topic_text:
                relevant_km.update(km_ids)
    
    # If no specific match, assume general kompetansemål
    if not relevant_km:
        relevant_km = {"km1", "km4", "km5"}  # General math skills
    
    return list(relevant_km)


def check_kompetansemaal_coverage(
    content_text: str,
    kompetansemaal_ids: List[str]
) -> Dict[str, float]:
    """
    Check how well the content covers each kompetansemål.
    
    Returns a dict with kompetansemål_id -> coverage score (0-1).
    """
    coverage = {}
    
    for km_id in kompetansemaal_ids:
        if km_id not in KOMPETANSEMAAL_MAT08_01:
            continue
        
        km = KOMPETANSEMAAL_MAT08_01[km_id]
        keywords = km["keywords"]
        
        # Count how many keywords are present
        found_keywords = sum(1 for kw in keywords if kw in content_text)
        
        # Calculate coverage (0-1)
        if len(keywords) > 0:
            coverage[km_id] = found_keywords / len(keywords)
        else:
            coverage[km_id] = 0.0
    
    return coverage


def kompetansemaal_alignment_scorer(
    output: Any,
    expected: Any = None,
    metadata: Dict[str, Any] = None
) -> Dict[str, Any]:
    """
    Braintrust scorer for kompetansemål alignment.
    
    Checks if the generated content aligns with the relevant UDIR kompetansemål
    for the module/submodule.
    
    Args:
        output: Generated content (slides, quiz, flashcards, or oppsummering)
        expected: Not used
        metadata: Must contain 'module_name' and 'submodule_name'
    
    Returns:
        Dict with 'score' (0-1) and 'metadata' with detailed breakdown
    """
    if not metadata:
        return {"score": 0.0, "metadata": {"error": "No metadata provided"}}
    
    module_name = metadata.get("module_name", "")
    submodule_name = metadata.get("submodule_name", "")
    
    if not module_name or not submodule_name:
        return {
            "score": 0.0,
            "metadata": {"error": "Missing module_name or submodule_name in metadata"}
        }
    
    # Identify relevant kompetansemål
    relevant_km_ids = identify_relevant_kompetansemaal(module_name, submodule_name)
    
    # Extract content text
    content_text = extract_content_text(output)
    
    # Check coverage
    coverage = check_kompetansemaal_coverage(content_text, relevant_km_ids)
    
    # Calculate weighted average score
    total_weight = 0.0
    weighted_score = 0.0
    
    for km_id, coverage_score in coverage.items():
        if km_id in KOMPETANSEMAAL_MAT08_01:
            weight = KOMPETANSEMAAL_MAT08_01[km_id]["weight"]
            weighted_score += coverage_score * weight
            total_weight += weight
    
    final_score = weighted_score / total_weight if total_weight > 0 else 0.0
    
    # Prepare detailed metadata
    detailed_coverage = {}
    for km_id in relevant_km_ids:
        if km_id in KOMPETANSEMAAL_MAT08_01:
            km = KOMPETANSEMAAL_MAT08_01[km_id]
            detailed_coverage[km_id] = {
                "text": km["text"],
                "coverage": coverage.get(km_id, 0.0),
                "weight": km["weight"]
            }
    
    return {
        "score": final_score,
        "metadata": {
            "module": module_name,
            "submodule": submodule_name,
            "relevant_kompetansemaal": relevant_km_ids,
            "coverage_by_km": detailed_coverage,
            "average_coverage": sum(coverage.values()) / len(coverage) if coverage else 0.0
        }
    }


def load_course_structure(course_code: str) -> Dict[str, Any]:
    """Load course structure to get module/submodule mapping."""
    structure_file = Path(f"output/{course_code}/course_structure.json")
    
    if not structure_file.exists():
        return {}
    
    with open(structure_file, "r", encoding="utf-8") as f:
        return json.load(f)


# Export for Braintrust
__all__ = [
    "kompetansemaal_alignment_scorer",
    "KOMPETANSEMAAL_MAT08_01",
    "TOPIC_TO_KOMPETANSEMAAL"
]

