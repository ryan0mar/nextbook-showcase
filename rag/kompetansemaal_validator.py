"""
Kompetansemål Validator - Ensures all kompetansemål keywords are covered.

This module implements two-pass generation:
1. Generate slides normally
2. Validate kompetansemål coverage
3. Add missing keywords if needed
"""

import json
import os
from typing import Dict, List, Any, Tuple

from openai import OpenAI
from rich.console import Console

console = Console()


class KompetansemaalValidator:
    """Validates and improves kompetansemål coverage in generated content."""
    
    def __init__(self):
        # Created on first use: the coverage check itself runs offline.
        self._client = None

    @property
    def client(self) -> OpenAI:
        if self._client is None:
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable not set")
            self._client = OpenAI(api_key=api_key)
        return self._client
    
    def check_coverage(
        self, 
        slides_output: Dict[str, Any], 
        required_keywords: Dict[str, List[str]]
    ) -> Tuple[Dict[str, List[str]], float]:
        """
        Check which keywords are missing from slides.
        
        Args:
            slides_output: The generated slides JSON
            required_keywords: Dict of {km_id: [keywords]}
        
        Returns:
            Tuple of (missing_keywords_dict, overall_coverage)
        """
        # Extract all text from slides
        all_text = self._extract_text(slides_output).lower()
        
        missing_keywords = {}
        total_keywords = 0
        found_keywords = 0
        
        for km_id, keywords in required_keywords.items():
            missing = []
            for keyword in keywords:
                total_keywords += 1
                # Check if keyword is in text (case-insensitive)
                if keyword.lower() not in all_text:
                    missing.append(keyword)
                else:
                    found_keywords += 1
            
            if missing:
                missing_keywords[km_id] = missing
        
        coverage = found_keywords / total_keywords if total_keywords > 0 else 0.0
        
        return missing_keywords, coverage
    
    def _extract_text(self, slides_output: Dict[str, Any]) -> str:
        """Extract all text from slides."""
        all_text = []
        
        if "slides" in slides_output and isinstance(slides_output["slides"], list):
            for slide in slides_output["slides"]:
                if "title" in slide:
                    all_text.append(slide["title"])
                if "bullets" in slide and isinstance(slide["bullets"], list):
                    all_text.extend(slide["bullets"])
                if "audio_transcript" in slide:
                    all_text.append(slide["audio_transcript"])
        
        return " ".join(all_text)
    
    def improve_slides(
        self,
        slides_output: Dict[str, Any],
        missing_keywords: Dict[str, List[str]],
        module_context: str,
        target_coverage: float = 0.90
    ) -> Dict[str, Any]:
        """
        Improve slides by adding missing keywords.
        
        Args:
            slides_output: Original slides JSON
            missing_keywords: Dict of {km_id: [missing keywords]}
            module_context: Context about the module
            target_coverage: Target coverage (default 90%)
        
        Returns:
            Improved slides JSON
        """
        if not missing_keywords:
            return slides_output
        
        console.print(f"[yellow]⚠️  Missing keywords detected. Adding them...[/yellow]")
        
        # Build prompt for improvement
        prompt = self._build_improvement_prompt(
            slides_output, 
            missing_keywords, 
            module_context
        )
        
        # Call GPT to add missing keywords
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {
                        "role": "system",
                        "content": "Du er en ekspert på norsk matematikk-pedagogikk. Din oppgave er å forbedre slides ved å legge til manglende nøkkelord på en naturlig måte."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                response_format={"type": "json_object"},
                temperature=0.3,  # Lower temperature for consistency
            )
            
            improved_json = json.loads(response.choices[0].message.content)
            
            # Validate that we now have the keywords
            new_missing, new_coverage = self.check_coverage(
                improved_json, 
                {km_id: keywords for km_id, keywords in missing_keywords.items()}
            )
            
            console.print(f"[green]✓ Coverage improved to: {new_coverage:.0%}[/green]")
            
            # Accept any improvement, don't retry (to avoid infinite loops)
            return improved_json
            
        except Exception as e:
            console.print(f"[red]✗ Error improving slides: {e}[/red]")
            return slides_output
    
    def _build_improvement_prompt(
        self,
        slides_output: Dict[str, Any],
        missing_keywords: Dict[str, List[str]],
        module_context: str
    ) -> str:
        """Build prompt for adding missing keywords."""
        
        slides_json = json.dumps(slides_output, ensure_ascii=False, indent=2)
        
        missing_str = ""
        for km_id, keywords in missing_keywords.items():
            missing_str += f"\n- {km_id}: {', '.join(keywords)}"
        
        prompt = f"""Du har generert slides for en modul, men noen viktige nøkkelord mangler.

**OPPGAVE:** Legg til de manglende nøkkelordene i slides på en NATURLIG måte.

**VIKTIG:**
1. Ikke bare legg til ordene - vev dem inn i eksisterende innhold
2. Behold strukturen (samme antall slides)
3. Ordene må passe naturlig inn i konteksten
4. Ikke gjenta samme ord flere ganger unødvendig
5. Svar med komplett JSON i samme format som input

**MODULKONTEKST:**
{module_context[:500]}...

**MANGLENDE NØKKELORD:**
{missing_str}

**EKSISTERENDE SLIDES:**
```json
{slides_json}
```

**OUTPUT:**
Returner forbedret slides JSON med de manglende nøkkelordene naturlig integrert.
"""
        
        return prompt
    
    def validate_and_improve(
        self,
        slides_output: Dict[str, Any],
        required_keywords: Dict[str, List[str]],
        module_context: str,
        target_coverage: float = 0.90
    ) -> Tuple[Dict[str, Any], float, float]:
        """
        Main method: Validate coverage and improve if needed.
        
        Args:
            slides_output: Generated slides
            required_keywords: Required keywords per KM
            module_context: Module context
            target_coverage: Target coverage (0.90 = 90%)
        
        Returns:
            Tuple of (improved_slides, initial_coverage, final_coverage)
        """
        # Check initial coverage
        missing_keywords, initial_coverage = self.check_coverage(
            slides_output, 
            required_keywords
        )
        
        console.print(f"[dim]Initial coverage: {initial_coverage:.0%}[/dim]")
        
        # If already above target, no need to improve
        if initial_coverage >= target_coverage:
            console.print(f"[green]✓ Already above target ({target_coverage:.0%})[/green]")
            return slides_output, initial_coverage, initial_coverage
        
        # Improve slides
        improved_slides = self.improve_slides(
            slides_output,
            missing_keywords,
            module_context,
            target_coverage
        )
        
        # Check final coverage
        _, final_coverage = self.check_coverage(improved_slides, required_keywords)
        
        return improved_slides, initial_coverage, final_coverage


# Example usage
if __name__ == "__main__":
    validator = KompetansemaalValidator()
    
    # Dummy slides
    dummy_slides = {
        "slides": [
            {
                "title": "Test",
                "bullets": ["Point 1", "Point 2"],
                "audio_transcript": "This is a test."
            }
        ]
    }
    
    # Required keywords
    required = {
        "km6": ["prosent", "prosentpoeng", "promille", "vekstfaktor"]
    }
    
    # Validate
    missing, coverage = validator.check_coverage(dummy_slides, required)
    console.print(f"Coverage: {coverage:.0%}")
    console.print(f"Missing: {missing}")

