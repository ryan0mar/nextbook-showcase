"""
Screenshot generator using Playwright with modern 2-column design.

Generates PNG screenshots of slides with optional images for video creation.
"""

import re
import base64
from pathlib import Path
from playwright.sync_api import sync_playwright
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

console = Console()


class ScreenshotGenerator:
    """Generate slide screenshots using Playwright with improved design."""
    
    def __init__(
        self,
        width: int = 1920,
        height: int = 1080
    ):
        """
        Initialize screenshot generator.
        
        Args:
            width: Screenshot width in pixels
            height: Screenshot height in pixels
        """
        self.width = width
        self.height = height
    
    def _slide_to_html(self, slide: dict, slide_num: int, total_slides: int, image_path: Path = None) -> str:
        """Convert slide to modern HTML with optional image."""
        import base64
        
        title = slide.get("title", "")
        bullets = slide.get("bullets", [])
        visual_description = slide.get("visual_description", "")
        
        # Process bullets to support markdown-style formatting and mathematical highlighting
        bullets_html = ""
        if bullets:
            bullets_html = "<ul>"
            for bullet in bullets:
                # Convert *italic* to <em> (bold removed for now)
                formatted_bullet = bullet
                # Italic
                formatted_bullet = re.sub(r'\*(.+?)\*', r'<em>\1</em>', formatted_bullet)
                # Highlight mathematical expressions and numbers
                formatted_bullet = re.sub(r'(\d+\s*%)', r'<span class="number-highlight">\1</span>', formatted_bullet)
                formatted_bullet = re.sub(r'(\d+/\d+)', r'<span class="formula-highlight">\1</span>', formatted_bullet)
                formatted_bullet = re.sub(r'(\(\d+/\d+\)\s*[×*]\s*\d+)', r'<span class="calculation-highlight">\1</span>', formatted_bullet)
                bullets_html += f"<li>{formatted_bullet}</li>"
            bullets_html += "</ul>"
        
        # No visuals - always use single column layout for text-only slides
        use_two_columns = False
        image_html = ""
        
        html = f"""<!DOCTYPE html>
<html lang="nb">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            width: {self.width}px;
            height: {self.height}px;
            background: linear-gradient(135deg, #1e3a8a 0%, #3b82f6 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
            overflow: hidden;
        }}
        
        .slide {{
            width: 92%;
            height: 92%;
            background: white;
            border-radius: 24px;
            box-shadow: 0 25px 70px rgba(0,0,0,0.4);
            padding: 60px;
            display: flex;
            flex-direction: column;
            position: relative;
        }}
        
        .header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 50px;
            padding-bottom: 20px;
            border-bottom: 3px solid #e5e7eb;
        }}
        
        h1 {{
            font-size: {64 if use_two_columns else 72}px;
            font-weight: 700;
            color: #1e293b;
            margin: 0;
            flex: 1;
        }}
        
        .slide-number {{
            font-size: 28px;
            color: #94a3b8;
            font-weight: 600;
            min-width: 150px;
            text-align: right;
        }}
        
        .content {{
            flex: 1;
            display: {'grid' if use_two_columns else 'block'};
            grid-template-columns: {'1fr 1fr' if use_two_columns else '1fr'};
            gap: 60px;
            align-items: center;
        }}
        
        .text-content {{
            {'padding-right: 30px;' if use_two_columns else ''}
        }}
        
        ul {{
            list-style: none;
            padding-left: 0;
        }}
        
        li {{
            font-size: {36 if use_two_columns else 44}px;
            color: #475569;
            margin-bottom: {28 if use_two_columns else 36}px;
            padding-left: 50px;
            position: relative;
            line-height: 1.6;
            font-weight: 400;
        }}
        
        li:before {{
            content: "▸";
            color: #3b82f6;
            font-size: {44 if use_two_columns else 54}px;
            position: absolute;
            left: 0;
            top: -2px;
            font-weight: bold;
        }}
        
        /* Bold formatting removed for now - will be added later */
        
        li em {{
            font-style: italic;
            color: #334155;
        }}

        /* Highlighting for mathematical expressions and key terms */
        li .math-highlight {{
            background-color: rgba(59, 130, 246, 0.15);
            padding: 1px 3px;
            border-radius: 2px;
            font-weight: 600;
        }}

        li .number-highlight {{
            color: #dc2626;
            font-weight: 700;
        }}

        li .formula-highlight {{
            background-color: rgba(16, 185, 129, 0.1);
            padding: 1px 3px;
            border-radius: 2px;
            font-weight: 600;
        }}

        li .calculation-highlight {{
            background-color: rgba(245, 158, 11, 0.1);
            padding: 1px 3px;
            border-radius: 2px;
            font-weight: 600;
        }}
        
        .image-container {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            height: 100%;
        }}
        
        .image-container img {{
            max-width: 100%;
            max-height: 600px;
            object-fit: contain;
            border-radius: 16px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.15);
        }}
        
        .image-caption {{
            margin-top: 20px;
            font-size: 22px;
            color: #64748b;
            font-style: italic;
            text-align: center;
            max-width: 90%;
            line-height: 1.4;
        }}
        
        .visual-placeholder {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            height: 100%;
            background: #f1f5f9;
            border-radius: 16px;
            padding: 40px;
            border: 3px dashed #cbd5e1;
        }}
        
        .placeholder-icon {{
            font-size: 80px;
            margin-bottom: 20px;
            opacity: 0.5;
        }}
        
        .placeholder-text {{
            font-size: 26px;
            color: #64748b;
            text-align: center;
            font-style: italic;
            line-height: 1.4;
        }}
        
        .footer {{
            position: absolute;
            bottom: 30px;
            left: 60px;
            right: 60px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 22px;
            color: #94a3b8;
        }}
        
        .course-info {{
            font-weight: 500;
        }}
    </style>
</head>
<body>
    <div class="slide">
        <div class="header">
            <h1>{title}</h1>
            <div class="slide-number">Slide {slide_num} / {total_slides}</div>
        </div>
        
        <div class="content">
            <div class="text-content">
                {bullets_html}
            </div>
            {image_html}
        </div>
        
        <div class="footer">
            <div class="course-info">Nextbook | Matematikk 1P</div>
        </div>
    </div>
</body>
</html>"""
        
        return html
    
    def generate_screenshots(
        self,
        slides_json_path: Path,
        output_dir: Path
    ) -> None:
        """
        Generate screenshots for all slides with optional images.
        
        Args:
            slides_json_path: Path to slides.json
            output_dir: Directory to save screenshots
        """
        import json
        
        # Load slides
        with open(slides_json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        slides = data.get("slides", [])
        
        if not slides:
            raise ValueError("No slides found in slides.json")
        
        # Create screenshot directory
        screenshot_dir = output_dir / "slide_screenshots"
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        
        # Check for images directory
        images_dir = output_dir / "slide_images"
        
        console.print(f"Generating screenshots for {len(slides)} slides...")
        
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": self.width, "height": self.height})
            
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                console=console,
            ) as progress:
                task = progress.add_task("Generating screenshots...", total=len(slides))
                
                for i, slide in enumerate(slides, 1):
                    screenshot_path = screenshot_dir / f"slide_{i:03d}.png"
                    
                    # Skip if already exists
                    if screenshot_path.exists():
                        progress.update(task, advance=1)
                        continue
                    
                    # Check for corresponding image (prioritize AI-generated visuals)
                    visuals_dir = output_dir / "slide_visuals"
                    image_path = visuals_dir / f"visual_slide_{i}.png"
                    
                    if not image_path.exists():
                        # Fallback to Unsplash images
                        image_path = images_dir / f"slide_{i:03d}.jpg"
                        if not image_path.exists():
                            image_path = None
                    
                    # Generate HTML with improved design
                    html = self._slide_to_html(slide, i, len(slides), image_path)
                    
                    # Save HTML for debugging
                    html_path = screenshot_dir / f"slide_{i:03d}.html"
                    with open(html_path, "w", encoding="utf-8") as f:
                        f.write(html)
                    
                    # Render and screenshot
                    try:
                        page.set_content(html)
                        page.wait_for_timeout(2000)  # Give more time for images to load
                        page.screenshot(path=str(screenshot_path), full_page=False)
                    except Exception as e:
                        console.print(f"[red]Error generating screenshot for slide {i}: {e}[/red]")
                    
                    progress.update(task, advance=1)
            
            browser.close()
        
        console.print(f"[green]✓ Screenshots saved to {screenshot_dir}[/green]")
