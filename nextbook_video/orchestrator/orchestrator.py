"""
Main orchestrator for the content generation pipeline.

Coordinates all steps from NDLA data fetching to final video generation.
"""

import yaml
from pathlib import Path
from typing import Optional, Dict, Any, List
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

from ..adapters.ndla_adapter import NDLAAdapter
from ..adapters import CourseStructure
from ..generators import (
    SlideGenerator,
    AudioGenerator,
    ScreenshotGenerator,
    VideoGenerator,
    VisualGenerator,
)


console = Console()


class Orchestrator:
    """
    Main orchestration engine for course generation.
    
    Manages the full pipeline:
    1. Load course configuration
    2. Fetch NDLA data
    3. Generate course structure
    4. Generate content (slides, quiz, flashcards, etc.)
    5. Generate media (audio, screenshots, video)
    6. Upload to Mux
    7. Create catalog JSON
    """
    
    def __init__(self, course_code: str, output_root: str = "output"):
        """
        Initialize orchestrator for a specific course.
        
        Args:
            course_code: Course code (e.g., "MAT08-01")
            output_root: Folder that holds one subfolder per course
        """
        self.course_code = course_code
        self.config = self._load_course_config()
        self.output_dir = Path(output_root) / course_code
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize adapter
        self.adapter = NDLAAdapter()
        
        console.print(f"[dim]Output directory: {self.output_dir}[/dim]")
    
    def _load_course_config(self) -> Dict[str, Any]:
        """Load course configuration from YAML file with standards fallback."""
        config_path = Path("config/course_configs") / f"{self.course_code}.yaml"

        # Load user configuration
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                user_config = yaml.safe_load(f)
            console.print(f"[dim]Loaded user config: {config_path}[/dim]")
        else:
            user_config = {}
            console.print(f"[dim]No user config found for {self.course_code}[/dim]")

        # Load standard configuration based on course type
        standard_config = self._load_standards(user_config)

        # Merge user config with standards (user config overrides standards)
        merged_config = {**standard_config, **user_config}

        # Generate output directory if using template
        if "output_dir_template" in merged_config and "output_dir" not in user_config:
            merged_config["output_dir"] = merged_config["output_dir_template"].format(course_code=self.course_code)

        console.print(f"[dim]Final config: {len(merged_config)} parameters[/dim]")
        return merged_config

    def _load_standards(self, user_config: Dict[str, Any]) -> Dict[str, Any]:
        """Load standard configuration based on course type."""
        # Determine course type from course code
        course_type = self._determine_course_type()

        # Load appropriate standard configuration
        if course_type == "mathematics":
            return self._load_mathematics_standards(user_config)
        elif course_type == "norwegian":
            return self._load_norwegian_standards(user_config)
        elif course_type == "social_studies":
            return self._load_social_studies_standards(user_config)
        else:
            # Fallback to basic defaults
            return {
                "pedagogical_profile": "config/pedagogical_profiles/matematikk_profil.md",
                "slides_per_submodule": "12-15",
                "voice": {
                    "provider": "elevenlabs",
                    "voice_id": "4kCDY3HJwvO7Zp3con83",
                    "model": "eleven_turbo_v2_5"
                }
            }

    def _determine_course_type(self) -> str:
        """Determine course type based on course code."""
        if self.course_code.startswith("MAT"):
            return "mathematics"
        elif self.course_code.startswith("NOR"):
            return "norwegian"
        elif self.course_code.startswith("SAM") or self.course_code.startswith("HIS"):
            return "social_studies"
        else:
            return "unknown"

    def _load_mathematics_standards(self, user_config: Dict[str, Any]) -> Dict[str, Any]:
        """Load mathematics standards configuration."""
        standards_path = Path("config/standards/mathematics_defaults.yaml")

        if not standards_path.exists():
            console.print(f"[yellow]⚠️  Mathematics standards not found: {standards_path}[/yellow]")
            return {}

        try:
            with open(standards_path, "r", encoding="utf-8") as f:
                standards = yaml.safe_load(f)

            if standards and "mathematics_defaults" in standards:
                console.print(f"[dim]Loaded mathematics standards[/dim]")
                return standards["mathematics_defaults"]
            else:
                console.print(f"[red]✗ Invalid mathematics standards file[/red]")
                return {}
        except Exception as e:
            console.print(f"[red]✗ Error loading mathematics standards: {e}[/red]")
            return {}

    def _load_norwegian_standards(self, user_config: Dict[str, Any]) -> Dict[str, Any]:
        """Load Norwegian standards configuration."""
        # TODO: Implement when Norwegian standards are created
        return {}

    def _load_social_studies_standards(self, user_config: Dict[str, Any]) -> Dict[str, Any]:
        """Load social studies standards configuration."""
        # TODO: Implement when social studies standards are created
        return {}

    def _load_pedagogical_profile(self) -> str:
        """Load pedagogical profile content."""
        profile_name = self.config.get("pedagogical_profile", "matematikk_profil")
        profile_path = Path("config/pedagogical_profiles") / f"{profile_name}.md"
        
        if not profile_path.exists():
            raise FileNotFoundError(f"Pedagogical profile not found: {profile_path}")
        
        with open(profile_path, "r", encoding="utf-8") as f:
            return f.read()
    
    def _load_kompetansemaal(self) -> str:
        """Load kompetansemål from UDIR læreplan."""
        kompetansemaal_path = Path("config/udir_lareplan") / f"{self.course_code}_kompetansemaal.md"

        if not kompetansemaal_path.exists():
            # Fallback: return empty string if not found
            return "Kompetansemål ikke tilgjengelig."

        with open(kompetansemaal_path, "r", encoding="utf-8") as f:
            return f.read()

    def _load_course_context(self) -> str:
        """Load course context file with comprehensive course information."""
        context_path = Path(self.config.get("course_context", f"config/course_contexts/{self.course_code}_context.md"))

        if not context_path.exists():
            raise FileNotFoundError(
                f"Course context file not found: {context_path}\n"
                "The original context files were built from exam material and are not included here."
            )

        with open(context_path, "r", encoding="utf-8") as f:
            return f.read()
    
    def _build_submodule_context(self, submodule_info: dict) -> str:
        """Build full context for submodule slide generation."""
        course_name = self.config.get("course_name", self.course_code)
        module_name = submodule_info["module_name"]
        submodule_name = submodule_info["submodule_name"]

        # Load comprehensive course context
        course_context = self._load_course_context()

        # Build enhanced context with full course information
        context = f"""# {submodule_name}

## Kursinformasjon
- **Kurs:** {course_name} ({self.course_code})
- **Modul:** {module_name}
- **Submodul:** {submodule_name}

## Fullstendig fagkontekst
{course_context}

## Spesifikt fokus for denne submodulen
"""
        
        # Try to load NDLA articles for this submodule
        submodule_dir = submodule_info["submodule_dir"]
        articles = list(submodule_dir.glob("article_*.txt"))
        
        if articles:
            context += "\n### NDLA-artikler:\n\n"
            for article_file in articles[:5]:  # Limit to 5 articles to avoid token limits
                try:
                    with open(article_file, "r", encoding="utf-8") as f:
                        article_content = f.read()
                        # Truncate if too long
                        if len(article_content) > 3000:
                            article_content = article_content[:3000] + "\n\n[... innhold avkortet ...]"
                        context += f"\n{article_content}\n\n---\n\n"
                except Exception as e:
                    continue
        else:
            # No articles found - use generic description
            context += f"""
Generer innhold basert på:
- Submodulens navn: "{submodule_name}"
- Modulens kontekst: "{module_name}"
- Kompetansemålene listet ovenfor
- Pedagogisk profil for matematikk

Selv om vi ikke har spesifikke NDLA-artikler for denne submodulen, 
lag pedagogisk solid innhold som:
- Forklarer grunnleggende konsepter
- Gir praktiske eksempler
- Knytter til relevante kompetansemål
- Følger den pedagogiske profilen
"""
        
        return context
    
    def _get_modules_dir(self) -> Path:
        """Get modules directory."""
        return self.output_dir / "modules"
    
    def _iter_submodules(self):
        """Iterate through all submodules in course structure."""
        structure_file = self.output_dir / "course_structure.json"
        if not structure_file.exists():
            raise FileNotFoundError("Course structure not found. Run step 5 first.")
        
        with open(structure_file, "r", encoding="utf-8") as f:
            import json
            structure = json.load(f)
        
        modules_dir = self._get_modules_dir()
        
        for module in structure.get("modules", []):
            module_name = module["name"]
            module_dir = modules_dir / module_name
            
            for submodule in module.get("submodules", []):
                submodule_name = submodule["name"]
                submodule_dir = module_dir / submodule_name
                
                yield {
                    "module_name": module_name,
                    "submodule_name": submodule_name,
                    "module_dir": module_dir,
                    "submodule_dir": submodule_dir,
                    "articles": submodule.get("articles", []),
                }
    
    def _step_1_fetch_lareplan(self) -> bool:
        """Step 1: Fetch læreplan from UDIR."""
        console.print("\n[bold]Step 1: Fetching læreplan from UDIR[/bold]")
        
        output_file = self.output_dir / "udir-laeringsplan.json"
        if output_file.exists():
            console.print("[dim]✓ Læreplan already exists, skipping[/dim]")
            return True
        
        try:
            lareplan = self.adapter.get_lareplan(self.course_code)
            
            with open(output_file, "w", encoding="utf-8") as f:
                import json
                json.dump(lareplan, f, indent=2, ensure_ascii=False)
            
            console.print(f"[green]✓ Læreplan saved to {output_file}[/green]")
            return True
        except Exception as e:
            console.print(f"[red]✗ Error fetching læreplan: {e}[/red]")
            return False
    
    def _step_2_find_subject_id(self) -> bool:
        """Step 2: Find NDLA subject ID."""
        console.print("\n[bold]Step 2: Finding NDLA subject ID[/bold]")
        
        output_file = self.output_dir / "ndla-subject-id.txt"
        if output_file.exists():
            console.print("[dim]✓ Subject ID already exists, skipping[/dim]")
            return True
        
        # Først: Sjekk om subject ID er angitt i config
        subject_id = self.config.get("ndla_subject_id")
        
        if subject_id:
            console.print(f"[dim]Using subject ID from config[/dim]")
            try:
                with open(output_file, "w", encoding="utf-8") as f:
                    f.write(subject_id)
                console.print(f"[green]✓ Subject ID: {subject_id}[/green]")
                return True
            except Exception as e:
                console.print(f"[red]✗ Error writing subject ID: {e}[/red]")
                return False
        
        # Hvis ikke i config, søk automatisk basert på kursnavn
        course_name = self.config.get("course_name")
        if not course_name:
            console.print("[red]✗ course_name not specified in config[/red]")
            return False
        
        console.print(f"[dim]Searching for subject ID based on course name: {course_name}[/dim]")
        try:
            subject_id = self.adapter.find_subject_id(course_name)
            
            if not subject_id:
                console.print(f"[red]✗ Could not find subject ID for '{course_name}'[/red]")
                return False
            
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(subject_id)
            
            console.print(f"[green]✓ Subject ID: {subject_id}[/green]")
            return True
        except Exception as e:
            console.print(f"[red]✗ Error finding subject ID: {e}[/red]")
            return False
    
    def _step_3_fetch_articles(self) -> bool:
        """Step 3: Fetch NDLA articles."""
        console.print("\n[bold]Step 3: Fetching NDLA articles[/bold]")
        
        # Check if subject ID exists
        subject_id_file = self.output_dir / "ndla-subject-id.txt"
        if not subject_id_file.exists():
            console.print("[red]✗ Subject ID not found. Run step 2 first.[/red]")
            return False
        
        with open(subject_id_file, "r", encoding="utf-8") as f:
            subject_id = f.read().strip()
        
        # Check if articles already fetched
        article_list_file = self.output_dir / "ndla-article-list.csv"
        if article_list_file.exists():
            console.print("[dim]✓ Article list already exists, skipping[/dim]")
            return True
        
        try:
            max_articles = self.config.get("data_sources", [{}])[0].get("max_articles", 1000)
            articles = self.adapter.get_articles_by_subject_id(subject_id, max_articles)
            
            # Write to CSV
            with open(article_list_file, "w", encoding="utf-8") as f:
                for article in articles:
                    f.write(f'"{article.id}","{article.title}"\n')
            
            console.print(f"[green]✓ Fetched {len(articles)} articles[/green]")
            return True
        except Exception as e:
            console.print(f"[red]✗ Error fetching articles: {e}[/red]")
            return False
    
    def _step_4_download_article_content(self) -> bool:
        """Step 4: Download full article content."""
        console.print("\n[bold]Step 4: Downloading article content[/bold]")
        
        # Check if article list exists
        article_list_file = self.output_dir / "ndla-article-list.csv"
        if not article_list_file.exists():
            console.print("[red]✗ Article list not found. Run step 3 first.[/red]")
            return False
        
        # Create article content directory
        article_content_dir = self.output_dir / "ndla-article-content"
        article_content_dir.mkdir(exist_ok=True)
        
        # Read article list
        articles_to_download = []
        with open(article_list_file, "r", encoding="utf-8") as f:
            for line in f:
                # Parse CSV line: "id","title"
                parts = line.strip().split('","')
                if len(parts) >= 2:
                    article_id = parts[0].strip('"')
                    article_title = parts[1].strip('"')
                    articles_to_download.append((article_id, article_title))
        
        console.print(f"Found {len(articles_to_download)} articles to download")
        
        # Download each article
        downloaded = 0
        skipped = 0
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            console=console,
        ) as progress:
            task = progress.add_task(
                "Downloading articles...", 
                total=len(articles_to_download)
            )
            
            for article_id, article_title in articles_to_download:
                # Create directory name: "id title"
                dir_name = f"{article_id} {article_title}"
                article_dir = article_content_dir / dir_name
                
                # Skip if already downloaded
                if (article_dir / "article.json").exists():
                    skipped += 1
                    progress.update(task, advance=1)
                    continue
                
                try:
                    self.adapter.download_article_content(article_id, article_dir)
                    downloaded += 1
                except Exception as e:
                    console.print(f"[dim red]Warning: Failed to download {article_id}: {e}[/dim red]")
                
                progress.update(task, advance=1)
        
        console.print(f"[green]✓ Downloaded: {downloaded}, Skipped: {skipped}[/green]")
        return True
    
    def _step_5_generate_course_structure(self) -> bool:
        """Step 5: Generate course structure from articles."""
        console.print("\n[bold]Step 5: Generating course structure[/bold]")
        
        output_file = self.output_dir / "course_structure.json"
        if output_file.exists():
            console.print("[dim]✓ Course structure already exists, skipping[/dim]")
            return True
        
        # Check prerequisites
        subject_id_file = self.output_dir / "ndla-subject-id.txt"
        article_content_dir = self.output_dir / "ndla-article-content"
        
        if not subject_id_file.exists():
            console.print("[red]✗ Subject ID not found. Run step 2 first.[/red]")
            return False
        
        if not article_content_dir.exists():
            console.print("[red]✗ Article content directory not found. Run step 4 first.[/red]")
            return False
        
        # Read subject ID
        with open(subject_id_file, "r", encoding="utf-8") as f:
            subject_id = f.read().strip()
        
        try:
            # Load course context for enhanced structure generation
            course_context = self._load_course_context()

            # Generate course structure with context
            structure = self.adapter.get_course_structure(
                self.course_code,
                subject_id,
                article_content_dir,
                course_context=course_context
            )

            # Save to JSON with additional context metadata
            with open(output_file, "w", encoding="utf-8") as f:
                import json
                json.dump(
                    {
                        "course_code": structure.course_code,
                        "course_name": structure.course_name,
                        "modules": structure.modules,
                        "metadata": structure.metadata,
                        "course_context": course_context[:5000] + "..." if len(course_context) > 5000 else course_context,  # Truncate for metadata
                        "exam_years": structure.exam_years or [],
                        "common_topics": structure.common_topics or {}
                    },
                    f,
                    indent=2,
                    ensure_ascii=False
                )
            
            # Print summary
            total_submodules = sum(len(m["submodules"]) for m in structure.modules)
            total_articles = sum(
                len(sm["articles"])
                for m in structure.modules
                for sm in m["submodules"]
            )

            console.print(f"[green]✓ Course structure generated:[/green]")
            console.print(f"  - Modules: {len(structure.modules)}")
            console.print(f"  - Submodules: {total_submodules}")
            console.print(f"  - Articles: {total_articles}")

            if structure.exam_years:
                console.print(f"  - Exam years: {', '.join(structure.exam_years)}")

            if structure.common_topics:
                top_topics = sorted(structure.common_topics.items(), key=lambda x: x[1], reverse=True)[:5]
                if top_topics:
                    console.print(f"  - Top topics: {', '.join(f'{topic}({count})' for topic, count in top_topics)}")

            if course_context:
                console.print(f"  - Context integration: ✓ ({len(course_context)} chars)")
            
            return True
        except Exception as e:
            console.print(f"[red]✗ Error generating course structure: {e}[/red]")
            return False
    
    def _step_6_generate_slides(self) -> bool:
        """Step 6: Generate slides for all submodules."""
        console.print("\n[bold]Step 6: Generating slides[/bold]")
        
        try:
            generator = SlideGenerator(
                model=self.config.get("ai_model", {}).get("model", "gpt-4o"),
                temperature=self.config.get("ai_model", {}).get("temperature", 0.7),
            )
            
            pedagogical_profile = self._load_pedagogical_profile()
            profile_path = Path("config/pedagogical_profiles") / f"{self.config.get('pedagogical_profile', 'matematikk_profil')}.md"
            instructions = generator.load_instructions(profile_path)
            
            total = sum(1 for _ in self._iter_submodules())
            generated = 0
            skipped = 0
            
            for submodule_info in self._iter_submodules():
                submodule_dir = submodule_info["submodule_dir"]
                submodule_dir.mkdir(parents=True, exist_ok=True)
                
                slides_file = submodule_dir / "slides.json"
                
                # Skip if already exists
                if slides_file.exists():
                    skipped += 1
                    continue
                
                console.print(f"[dim]Generating slides for: {submodule_info['module_name']} → {submodule_info['submodule_name']}[/dim]")
                
                # Build context with real kompetansemål and NDLA content
                context = self._build_submodule_context(submodule_info)
                
                # Generate slides
                slides = generator.generate_slides(context, instructions)
                generator.save_slides(slides, submodule_dir, submodule_info['submodule_name'])
                generated += 1
            
            console.print(f"[green]✓ Generated: {generated}, Skipped: {skipped}[/green]")
            return True
            
        except Exception as e:
            console.print(f"[red]✗ Error generating slides: {e}[/red]")
            import traceback
            traceback.print_exc()
            return False
    
    def _step_7_generate_visuals(self) -> bool:
        """Step 7: Generate AI pedagogical visuals for slides."""
        console.print("\n[bold]Step 7: Generating pedagogical visuals[/bold]")
        
        try:
            total = sum(1 for _ in self._iter_submodules())
            generated = 0
            skipped = 0
            
            for submodule_info in self._iter_submodules():
                submodule_dir = submodule_info["submodule_dir"]
                slides_path = submodule_dir / "slides.json"
                
                if not slides_path.exists():
                    console.print(f"[yellow]Warning: No slides.json found for {submodule_info['submodule_name']}, skipping[/yellow]")
                    continue
                
                # Create visual generator for this submodule
                visuals_dir = submodule_dir / "slide_visuals"
                visuals_dir.mkdir(parents=True, exist_ok=True)
                
                # Check if visuals already exist
                if any(visuals_dir.glob("*.png")):
                    skipped += 1
                    continue
                
                console.print(f"[dim]Generating visuals for: {submodule_info['module_name']} → {submodule_info['submodule_name']}[/dim]")
                
                generator = VisualGenerator(visuals_dir)
                visual_paths = generator.generate_visuals_for_slides(slides_path)
                
                if visual_paths:
                    console.print(f"[green]  ✓ Generated {len(visual_paths)} visuals[/green]")
                    generated += 1
                else:
                    console.print(f"[dim]  No visuals needed for this submodule[/dim]")
                    skipped += 1
            
            console.print(f"[green]✓ Generated visuals for {generated} submodules, Skipped: {skipped}[/green]")
            return True
            
        except Exception as e:
            console.print(f"[red]✗ Error generating visuals: {e}[/red]")
            import traceback
            traceback.print_exc()
            return False
    
    def _step_8_generate_audio(self) -> bool:
        """Step 8: Generate audio for all slides."""
        console.print("\n[bold]Step 8: Generating audio[/bold]")
        
        try:
            generator = AudioGenerator()
            
            for submodule_info in self._iter_submodules():
                submodule_dir = submodule_info["submodule_dir"]
                slides_file = submodule_dir / "slides.json"
                
                if not slides_file.exists():
                    console.print(f"[yellow]Warning: No slides found for {submodule_info['submodule_name']}, skipping[/yellow]")
                    continue
                
                console.print(f"[dim]Generating audio for: {submodule_info['submodule_name']}[/dim]")
                generator.generate_slide_audio(slides_file, submodule_dir)
            
            console.print(f"[green]✓ Audio generation complete[/green]")
            return True
            
        except Exception as e:
            console.print(f"[red]✗ Error generating audio: {e}[/red]")
            import traceback
            traceback.print_exc()
            return False
    
    def _step_9_generate_screenshots(self) -> bool:
        """Step 9: Generate screenshots for all slides."""
        console.print("\n[bold]Step 9: Generating screenshots[/bold]")
        
        try:
            generator = ScreenshotGenerator()
            
            for submodule_info in self._iter_submodules():
                submodule_dir = submodule_info["submodule_dir"]
                slides_file = submodule_dir / "slides.json"
                
                if not slides_file.exists():
                    console.print(f"[yellow]Warning: No slides found for {submodule_info['submodule_name']}, skipping[/yellow]")
                    continue
                
                console.print(f"[dim]Generating screenshots for: {submodule_info['submodule_name']}[/dim]")
                generator.generate_screenshots(slides_file, submodule_dir)
            
            console.print(f"[green]✓ Screenshot generation complete[/green]")
            return True
            
        except Exception as e:
            console.print(f"[red]✗ Error generating screenshots: {e}[/red]")
            import traceback
            traceback.print_exc()
            return False
    
    def _step_10_generate_videos(self) -> bool:
        """Step 10: Generate videos for all submodules."""
        console.print("\n[bold]Step 10: Generating videos[/bold]")
        
        try:
            generator = VideoGenerator()
            
            for submodule_info in self._iter_submodules():
                submodule_dir = submodule_info["submodule_dir"]
                screenshots_dir = submodule_dir / "slide_screenshots"
                audio_dir = submodule_dir / "slide_audio"
                video_path = submodule_dir / "slides.mp4"
                
                if not screenshots_dir.exists() or not audio_dir.exists():
                    console.print(f"[yellow]Warning: Missing assets for {submodule_info['submodule_name']}, skipping[/yellow]")
                    continue
                
                if video_path.exists():
                    console.print(f"[dim]Video already exists for {submodule_info['submodule_name']}, skipping[/dim]")
                    continue
                
                console.print(f"[dim]Generating video for: {submodule_info['submodule_name']}[/dim]")
                generator.generate_video(screenshots_dir, audio_dir, video_path)
            
            console.print(f"[green]✓ Video generation complete[/green]")
            return True
            
        except Exception as e:
            console.print(f"[red]✗ Error generating videos: {e}[/red]")
            import traceback
            traceback.print_exc()
            return False
    
    def _step_11_upload_to_mux(self) -> bool:
        """Step 11: Upload videos to Mux."""
        console.print("\n[bold]Step 11: Uploading to Mux[/bold]")
        
        try:
            from ..utils.mux_uploader import MuxUploader  # optional dependency

            uploader = MuxUploader()
            
            for submodule_info in self._iter_submodules():
                submodule_dir = submodule_info["submodule_dir"]
                video_path = submodule_dir / "slides.mp4"
                metadata_path = submodule_dir / "mux_upload_metadata.json"
                
                if not video_path.exists():
                    console.print(f"[yellow]Warning: No video found for {submodule_info['submodule_name']}, skipping[/yellow]")
                    continue
                
                if metadata_path.exists():
                    console.print(f"[dim]Already uploaded: {submodule_info['submodule_name']}, skipping[/dim]")
                    continue
                
                console.print(f"[dim]Uploading: {submodule_info['submodule_name']}[/dim]")
                
                metadata = uploader.upload_video(
                    video_path,
                    metadata={
                        "course_code": self.course_code,
                        "module_name": submodule_info["module_name"],
                        "submodule_name": submodule_info["submodule_name"],
                    }
                )
                
                uploader.save_upload_metadata(metadata, submodule_dir)
            
            console.print(f"[green]✓ Upload to Mux complete[/green]")
            return True
            
        except Exception as e:
            console.print(f"[red]✗ Error uploading to Mux: {e}[/red]")
            import traceback
            traceback.print_exc()
            return False
    
    def run(self, steps: Optional[str] = None, skip_cache: bool = False) -> None:
        """
        Run the pipeline.
        
        Args:
            steps: Optional step range (e.g., "1-5" or "3")
            skip_cache: If True, regenerate everything
        """
        # Parse step range
        step_range = self._parse_step_range(steps) if steps else range(1, 12)  # Default: all steps
        
        console.print(f"\n[bold cyan]Starting pipeline for {self.course_code}[/bold cyan]")
        console.print(f"[dim]Running steps: {list(step_range)}[/dim]\n")
        
        # Execute steps
        step_functions = {
            1: self._step_1_fetch_lareplan,
            2: self._step_2_find_subject_id,
            3: self._step_3_fetch_articles,
            4: self._step_4_download_article_content,
            5: self._step_5_generate_course_structure,
            6: self._step_6_generate_slides,
            7: self._step_7_generate_visuals,
            8: self._step_8_generate_audio,
            9: self._step_9_generate_screenshots,
            10: self._step_10_generate_videos,
            11: self._step_11_upload_to_mux,
        }
        
        for step_num in step_range:
            if step_num not in step_functions:
                console.print(f"[yellow]⚠️  Step {step_num} not implemented yet[/yellow]")
                continue
            
            success = step_functions[step_num]()
            
            if not success:
                console.print(f"\n[bold red]Pipeline failed at step {step_num}[/bold red]")
                raise RuntimeError(f"Pipeline failed at step {step_num}")
        
        console.print("\n[bold green]✅ Pipeline completed successfully![/bold green]")
    
    def _parse_step_range(self, steps: str) -> range:
        """
        Parse step range string.
        
        Examples:
            "1-5" -> range(1, 6)
            "3" -> range(3, 4)
            "1,3,5" -> Not supported yet, will use first number
        """
        if "-" in steps:
            start, end = steps.split("-")
            return range(int(start), int(end) + 1)
        else:
            step = int(steps)
            return range(step, step + 1)

