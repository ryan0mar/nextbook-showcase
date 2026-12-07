"""
Audio generator with hybrid TTS support.

Tries ElevenLabs first (Norwegian voice "Olaf"), falls back to OpenAI TTS.
"""

import os
from pathlib import Path
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

console = Console()


class AudioGenerator:
    """Generate audio files using ElevenLabs (preferred) or OpenAI TTS (fallback)."""
    
    def __init__(
        self,
        voice_id: str = os.getenv("ELEVENLABS_VOICE_ID", "4kCDY3HJwvO7Zp3con83"),  # Sebastian (Norwegian voice from the ElevenLabs library)
        elevenlabs_model: str = "eleven_turbo_v2_5",  # Norwegian model
        openai_model: str = "tts-1",
        openai_voice: str = "nova",
        voice_settings: dict = None
    ):
        """
        Initialize audio generator with hybrid TTS support.
        
        Args:
            voice_id: ElevenLabs voice ID (default: Sebastian the Norwegian - more engaging)
            elevenlabs_model: ElevenLabs model name
            openai_model: OpenAI TTS model (fallback)
            openai_voice: OpenAI voice (fallback)
        """
        self.elevenlabs_available = False
        self.openai_available = False
        
        # Try to initialize ElevenLabs
        elevenlabs_key = os.getenv("ELEVENLABS_API_KEY")
        if elevenlabs_key:
            try:
                from elevenlabs import ElevenLabs
                self.elevenlabs_client = ElevenLabs(api_key=elevenlabs_key)
                self.voice_id = voice_id
                self.elevenlabs_model = elevenlabs_model
                self.elevenlabs_available = True
                console.print("[dim]ElevenLabs TTS enabled (Norwegian voice)[/dim]")
            except Exception as e:
                console.print(f"[yellow]ElevenLabs init failed: {e}[/yellow]")
        
        # Try to initialize OpenAI as fallback
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            try:
                from openai import OpenAI
                self.openai_client = OpenAI(api_key=openai_key)
                self.openai_model = openai_model
                self.openai_voice = openai_voice
                self.openai_available = True
                if not self.elevenlabs_available:
                    console.print("[dim]OpenAI TTS enabled (fallback)[/dim]")
            except Exception as e:
                console.print(f"[yellow]OpenAI init failed: {e}[/yellow]")
        
        if not self.elevenlabs_available and not self.openai_available:
            # Not fatal here: slides that already have audio are skipped.
            console.print("[dim]No TTS key set – only cached audio can be used[/dim]")
    
    def generate_audio(
        self,
        text: str,
        output_path: Path
    ) -> None:
        """
        Generate audio file from text (tries ElevenLabs, falls back to OpenAI).
        
        Args:
            text: Text to convert to speech
            output_path: Path to save MP3 file
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Try ElevenLabs first
        if self.elevenlabs_available:
            try:
                # Determine voice settings for more engaging delivery
                voice_settings = self._get_voice_settings(text, output_path)

                audio_generator = self.elevenlabs_client.text_to_speech.convert(
                    voice_id=self.voice_id,
                    model_id=self.elevenlabs_model,
                    text=text,
                    voice_settings=voice_settings,
                )

                with open(output_path, "wb") as f:
                    for chunk in audio_generator:
                        f.write(chunk)
                return
            except Exception as e:
                console.print(f"[yellow]ElevenLabs failed, trying OpenAI: {e}[/yellow]")
        
        # Fallback to OpenAI
        if self.openai_available:
            try:
                response = self.openai_client.audio.speech.create(
                    model=self.openai_model,
                    voice=self.openai_voice,
                    input=text,
                )
                response.stream_to_file(str(output_path))  # Convert Path to string
                return
            except Exception as e:
                raise Exception(f"Both TTS services failed. ElevenLabs and OpenAI errors: {e}")
        
        raise Exception("No TTS service available (set ELEVENLABS_API_KEY or OPENAI_API_KEY)")

    def _get_voice_settings(self, text: str, output_path: Path) -> dict:
        """
        Determine voice settings for a more natural and engaging delivery.
        Lower stability allows for more expression and a slightly faster pace.
        Higher style exaggeration encourages more vocal intonation.
        """
        # New default settings for a more natural, expressive delivery
        settings = {
            "stability": 0.45,
            "similarity_boost": 0.75,
            "style": 0.4,  # Let's start with a moderate style exaggeration
            "use_speaker_boost": True
        }

        # Vary settings based on content type
        text_lower = text.lower()

        # Enthusiastic for intros. Low stability, high style.
        if any(keyword in text_lower for keyword in ["velkommen", "hei", "introduksjon"]):
            settings.update({"stability": 0.4, "style": 0.8})

        # Focused for examples. A bit more stable, but still expressive.
        elif any(keyword in text_lower for keyword in ["eksempel", "la oss se", "prøv"]):
            settings.update({"stability": 0.5, "style": 0.5})

        # More serious/clear for important points. Higher stability to ensure clarity.
        elif any(keyword in text_lower for keyword in ["viktig", "husk", "feil", "formel"]):
            settings.update({"stability": 0.6, "style": 0.2})

        # Confident for conclusions.
        elif any(keyword in text_lower for keyword in ["oppsummering", "konklusjon", "til slutt"]):
            settings.update({"stability": 0.4, "style": 0.7})

        # Inquisitive for questions. Very low stability, very high style.
        elif any(keyword in text_lower for keyword in ["?", "spørsmål", "hvordan"]):
            settings.update({"stability": 0.35, "style": 0.9})

        # Deliberate for mathematical concepts, but not overly robotic.
        elif any(keyword in text_lower for keyword in ["%", "prosent", "beregning"]):
            settings.update({"stability": 0.55, "style": 0.3})

        return settings

    def generate_slide_audio(
        self,
        slides_json_path: Path,
        output_dir: Path
    ) -> None:
        """
        Generate audio files for all slides.
        
        Args:
            slides_json_path: Path to slides.json
            output_dir: Directory to save audio files
        """
        import json
        
        # Load slides
        with open(slides_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        slides = data.get("slides", [])
        
        if not slides:
            raise ValueError("No slides found in slides.json")
        
        # Create audio directory
        audio_dir = output_dir / "slide_audio"
        audio_dir.mkdir(parents=True, exist_ok=True)
        
        console.print(f"Generating audio for {len(slides)} slides...")
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("Generating audio...", total=len(slides))
            
            for i, slide in enumerate(slides, 1):
                audio_path = audio_dir / f"slide_{i:03d}.mp3"
                
                # Skip if already exists
                if audio_path.exists():
                    progress.update(task, advance=1)
                    continue
                
                transcript = slide.get("audio_transcript", "")
                if not transcript:
                    console.print(f"[yellow]Warning: Slide {i} has no audio transcript[/yellow]")
                    progress.update(task, advance=1)
                    continue
                
                try:
                    self.generate_audio(transcript, audio_path)
                except Exception as e:
                    console.print(f"[red]Error generating audio for slide {i}: {e}[/red]")
                
                progress.update(task, advance=1)
        
        console.print(f"[green]✓ Audio files saved to {audio_dir}[/green]")
