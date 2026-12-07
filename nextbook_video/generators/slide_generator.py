"""
Slide generator using AI (OpenAI structured output).

Generates slide content + audio transcripts based on NDLA articles and pedagogical profiles.
"""

import json
import os
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel, Field
from openai import OpenAI


class Slide(BaseModel):
    """Single slide with title, bullets, and audio transcript."""
    title: str = Field(..., description="Title of the slide")
    bullets: List[str] = Field(..., description="List of bullet points for the slide")
    audio_transcript: str = Field(
        ..., description="Audio transcript content for the slide"
    )


class SlidesOutput(BaseModel):
    """Complete slideshow output."""
    slides: List[Slide] = Field(..., description="List of slides for the submodule")


class SlideGenerator:
    """
    Generate slides using AI based on article content and pedagogical profile.
    
    Uses OpenAI's structured output feature to guarantee valid JSON.
    """
    
    def __init__(
        self,
        model: str = "gpt-4o",
        temperature: float = 0.7,
        max_tokens: int = 4000
    ):
        """
        Initialize slide generator.
        
        Args:
            model: OpenAI model to use
            temperature: Sampling temperature
            max_tokens: Maximum tokens in response
        """
        self._client = None  # created on first use, so cached runs need no key
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
    
    @property
    def client(self) -> OpenAI:
        if self._client is None:
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY environment variable not set")
            self._client = OpenAI(api_key=api_key)
        return self._client

    def generate_slides(
        self,
        context: str,
        instructions: str,
        stream: bool = True
    ) -> SlidesOutput:
        """
        Generate slides using AI.
        
        Args:
            context: Full context (læreplan + course structure + articles)
            instructions: Instructions from pedagogical profile
            stream: Whether to stream the response
            
        Returns:
            SlidesOutput with all slides
        """
        # Create chat completion with structured output
        response = self.client.beta.chat.completions.parse(
            model=self.model,
            messages=[
                {"role": "system", "content": context},
                {"role": "user", "content": instructions},
            ],
            response_format=SlidesOutput,
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        
        # Parse the structured response
        slides_output = response.choices[0].message.parsed
        
        if not slides_output:
            raise ValueError("Failed to parse slides from AI response")
        
        return slides_output
    
    def slides_to_markdown(
        self,
        slides: SlidesOutput,
        submodule_title: str
    ) -> str:
        """
        Convert slides to markdown format for QA.
        
        Args:
            slides: SlidesOutput object
            submodule_title: Title of the submodule
            
        Returns:
            Markdown string
        """
        markdown_lines = []
        
        # Add the submodule title as main heading
        markdown_lines.append(f"# Slides for: {submodule_title}")
        markdown_lines.append("")
        
        for i, slide in enumerate(slides.slides, 1):
            # Slide header
            markdown_lines.append(f"### Slide {i}: {slide.title}")
            markdown_lines.append("")
            
            # Bullet points
            if slide.bullets:
                for bullet in slide.bullets:
                    markdown_lines.append(f"- {bullet}")
                markdown_lines.append("")
            
            # Audio transcript
            markdown_lines.append("**Audio Transcript:**")
            markdown_lines.append(f"{slide.audio_transcript}")
            markdown_lines.append("")
            
            # Add separator between slides (except for the last slide)
            if i < len(slides.slides):
                markdown_lines.append("---")
                markdown_lines.append("")
        
        return "\n".join(markdown_lines)
    
    def save_slides(
        self,
        slides: SlidesOutput,
        output_dir: Path,
        submodule_title: str
    ) -> None:
        """
        Save slides to JSON and markdown files.
        
        Args:
            slides: SlidesOutput object
            output_dir: Directory to save files
            submodule_title: Title of the submodule
        """
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Save JSON
        json_path = output_dir / "slides.json"
        with open(json_path, "w", encoding="utf-8") as f:
            import json
            f.write(json.dumps(slides.model_dump(), indent=2, ensure_ascii=False))
        
        # Save markdown
        markdown_path = output_dir / "slides.md"
        markdown_content = self.slides_to_markdown(slides, submodule_title)
        with open(markdown_path, "w", encoding="utf-8") as f:
            f.write(markdown_content)
    
    def load_context_file(self, context_file: Path) -> str:
        """Load AI context from markdown file."""
        if not context_file.exists():
            raise FileNotFoundError(f"Context file not found: {context_file}")
        
        with open(context_file, "r", encoding="utf-8") as f:
            return f.read()
    
    def load_instructions(self, pedagogical_profile_path: Path) -> str:
        """
        Load slide generation instructions from pedagogical profile.
        
        Args:
            pedagogical_profile_path: Path to pedagogical profile markdown
            
        Returns:
            Instructions string
        """
        if not pedagogical_profile_path.exists():
            raise FileNotFoundError(f"Pedagogical profile not found: {pedagogical_profile_path}")
        
        with open(pedagogical_profile_path, "r", encoding="utf-8") as f:
            profile_content = f.read()
        
        # Add slide-specific instructions with pedagogical scaffolding
        instructions = f"""# Slide Generation Instructions - Pedagogisk Tilnærming

You are generating an INTRODUCTORY VIDEO for Norwegian videregående students encountering this concept for the FIRST time.

## CRITICAL PEDAGOGICAL PRINCIPLES:

### 1. ONE CONCEPT AT A TIME
- Focus on a SINGLE mathematical concept
- Do NOT introduce multiple new concepts simultaneously
- Build understanding step-by-step

### 2. SCAFFOLDING (Stillas-pedagogikk)
- Start with what students already know
- Build new knowledge on existing foundation
- Progress: Concrete → Abstract

### 3. MULTIPLE EXAMPLES (Minimum 3)
- Example 1: Simple, basic application
- Example 2: Medium complexity
- Example 3: Challenging or real-world application
- Each example must have DETAILED step-by-step explanation

### 4. FOCUS ON BULLET POINTS ONLY
- NO visual descriptions or images needed
- Focus entirely on clear, formatted bullet points
- Visuals removed for now - can be added later when perfected

### 5. CLEAR AND FORMATTED BULLET POINTS
- Use *italic* for emphasis and notes
- Examples: "*Husk:* Del alltid på 100 først"
- Keep bullets concise (5-8 words ideal)
- Focus on what students see/hear at that moment
- Each bullet should be self-contained and clear
- NO bold formatting - keep it simple and clean

### 6. AUDIO TRANSCRIPT TIMING AND DELIVERY
- Include natural pauses after complex concepts: "...prosent betyr per hundre. [pause] Dette er viktig å forstå før vi går videre."
- Use varied pacing: Speak slightly slower for explanations, faster for examples
- Add rhetorical pauses: "Hvordan finner vi 25% av 400 kroner? [pause] La oss tenke steg for steg."
- Emphasize key mathematical terms: "Vi må *alltid* dele på hundre først"
- Build anticipation: "Nå skal vi se på et praktisk eksempel..."

## Pedagogical Profile:
{profile_content}

## REQUIRED SLIDE STRUCTURE (12-15 slides):

### Opening Slides (3 slides)

**Slide 1: "Velkommen" (Intro)**
- Title: Topic name
- Bullets: Course, Module, What we'll learn today
- Audio (30-45 sec): Warm welcome, why this topic matters in real life
- Visual: Relevant real-world image

**Slide 2: "Kompetansemål"**
- Bullets: 2-3 most relevant goals from læreplan
- Audio (30-45 sec): What students will be able to DO after this lesson
- Visual: Education/learning theme

**Slide 3: "Forhåndskunnskap"**
- Bullets: What students should know before starting (2-3 items)
- Audio (30-45 sec): Quick recap of prerequisite concepts
- Visual: Foundation/building blocks theme

### Core Teaching Slides (6-9 slides)

**Slides 4-5: "Forklaring" (Concept Explanation)**
- Slide 4: Definition and basic explanation
  * Bullets: 2-3 key points about the concept
  * Audio (60-90 sec): Detailed explanation, use analogies
  * Visual: Diagram illustrating the concept
  
- Slide 5: Why it works / Mathematical reasoning
  * Bullets: 2-3 points explaining the "why"
  * Audio (60-90 sec): Connect to students' intuition
  * Visual: Visual proof or reasoning diagram

**Slides 6-7: "Eksempel 1 - Grunnleggende"**
- Slide 6: Present the problem
  * Bullets: The problem statement, what we need to find
  * Audio (45-60 sec): "La oss se på et enkelt eksempel..."
  * Visual: Problem visualization
  
- Slide 7: Solution step-by-step
  * Bullets: Each step of the solution (2-4 steps)
  * Audio (60-90 sec): Explain WHY each step, not just WHAT
  * Visual: Solution steps illustrated

**Slides 8-9: "Eksempel 2 - Middels Nivå"**
- Slide 8: Present the problem (more complex)
  * Bullets: Problem statement with more details
  * Audio (45-60 sec): Connect to previous example
  * Visual: Problem visualization
  
- Slide 9: Solution with explanation
  * Bullets: Key steps (highlight differences from Example 1)
  * Audio (60-90 sec): Detailed walkthrough
  * Visual: Solution illustrated

**Slides 10-11: "Eksempel 3 - Utfordrende/Praktisk"**
- Slide 10: Real-world problem
  * Bullets: Practical situation, what needs solving
  * Audio (45-60 sec): Why this matters in real life
  * Visual: Real-world context image
  
- Slide 11: Solution approach
  * Bullets: Strategy and key steps
  * Audio (60-90 sec): Problem-solving strategy
  * Visual: Solution process

**Slide 12: "Vanlige Feil og Tips"**
- Bullets: 3-4 common mistakes students make
- Audio (45-60 sec): How to avoid these mistakes
- Visual: Warning/tips theme with examples of errors

### Closing Slides (2 slides)

**Slide 13: "Oppsummering"**
- Bullets: 3-4 key takeaways from the lesson
- Audio (45-60 sec): Recap main points
- Visual: Summary/checklist theme

**Slide 14: "Neste Steg"**
- Bullets: What comes next, how to practice
- Audio (30-45 sec): Encourage practice, preview next topic
- Visual: Progress/pathway theme

## DETAILED GUIDELINES FOR EACH SLIDE:

### Bullet Points:
- Maximum 3-4 bullets per slide
- Each bullet: 5-10 words maximum
- Use simple, clear language
- Avoid jargon unless necessary (and explain it)

### Audio Transcripts:
- Length: 30-90 seconds per slide (based on complexity)
- Tone: Conversational, warm, encouraging
- Structure: 
  * Start: "La oss se på..." / "Nå skal vi..."
  * Middle: Detailed explanation with examples
  * End: Connect to next slide or recap
- Include:
  * WHY things work, not just HOW
  * Connections to real life
  * Analogies when helpful
  * Encouragement and positive language

### Visual Elements (MANDATORY for every slide):
- visual_description: Specific description of what should be shown
  * For concepts: "Diagram showing X with labeled parts Y and Z"
  * For examples: "Step-by-step visual showing calculation"
  * For real-world: "Photo of [specific situation]"
- image_search_query: 2-4 English keywords (e.g., "math calculation steps", "algebra equation board")

### Example Quality Standards:
Each example must include:
1. Clear problem statement
2. Given information highlighted
3. What we're looking for
4. Step-by-step solution
5. Final answer with units
6. Explanation of WHY each step

## IMPORTANT REMINDERS:
- All content in Norwegian Bokmål
- Target video length: 5-7 minutes (12-15 slides × 30-45 seconds)
- Assume students are seeing this for the FIRST time
- Build confidence through progressive examples
- Connect mathematics to real-world use

Generate slides now based on the provided context. Remember: QUALITY over quantity. Deep understanding of ONE concept is better than surface knowledge of many.
"""
        
        return instructions

