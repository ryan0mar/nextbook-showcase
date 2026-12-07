"""
Video generator using MoviePy.

Combines slide screenshots with audio to create videos.
"""

from pathlib import Path
try:
    from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips
except ImportError:
    # Fallback for newer moviepy versions
    from moviepy import ImageClip, AudioFileClip, concatenate_videoclips
from rich.console import Console

console = Console()


class VideoGenerator:
    """Generate videos from slides and audio."""
    
    def __init__(
        self,
        fps: int = 24,
        padding_seconds: float = 1.0
    ):
        """
        Initialize video generator.
        
        Args:
            fps: Frames per second
            padding_seconds: Silence padding between slides
        """
        self.fps = fps
        self.padding_seconds = padding_seconds
    
    def generate_video(
        self,
        screenshots_dir: Path,
        audio_dir: Path,
        output_path: Path
    ) -> None:
        """
        Generate video from screenshots and audio.
        
        Args:
            screenshots_dir: Directory containing slide screenshots
            audio_dir: Directory containing slide audio files
            output_path: Path to save video (e.g., "slides.mp4")
        """
        import json
        
        # Find all screenshots and audio files
        screenshots = sorted(screenshots_dir.glob("slide_*.png"))
        audio_files = sorted(audio_dir.glob("slide_*.mp3"))
        
        if not screenshots:
            raise ValueError(f"No screenshots found in {screenshots_dir}")
        
        if not audio_files:
            raise ValueError(f"No audio files found in {audio_dir}")
        
        if len(screenshots) != len(audio_files):
            console.print(f"[yellow]Warning: {len(screenshots)} screenshots but {len(audio_files)} audio files[/yellow]")
        
        console.print(f"Creating video from {len(screenshots)} slides...")
        
        # Create video clips for each slide
        clips = []
        
        for i, (screenshot, audio) in enumerate(zip(screenshots, audio_files), 1):
            console.print(f"[dim]Processing slide {i}/{len(screenshots)}...[/dim]")
            
            # Load audio to get duration
            audio_clip = AudioFileClip(str(audio))
            duration = audio_clip.duration + self.padding_seconds
            
            # Create image clip with audio (using newer MoviePy API)
            image_clip = ImageClip(str(screenshot)).with_duration(duration)
            image_clip = image_clip.with_audio(audio_clip)
            
            clips.append(image_clip)
        
        # Concatenate all clips
        console.print("[dim]Concatenating clips...[/dim]")
        final_video = concatenate_videoclips(clips, method="compose")
        
        # Write video file
        output_path.parent.mkdir(parents=True, exist_ok=True)
        console.print(f"[dim]Writing video to {output_path}...[/dim]")
        
        final_video.write_videofile(
            str(output_path),
            fps=self.fps,
            codec="libx264",
            audio_codec="aac",
            preset="medium",
            logger=None  # Suppress moviepy progress
        )
        
        # Clean up
        final_video.close()
        for clip in clips:
            clip.close()
        
        console.print(f"[green]✓ Video saved to {output_path}[/green]")
        console.print(f"[dim]Duration: {final_video.duration:.1f} seconds ({final_video.duration/60:.1f} minutes)[/dim]")

