"""
Visual Generator

Generates pedagogical visualizations for math concepts using Matplotlib.
Analyzes slide content and creates appropriate diagrams, charts, and step-by-step illustrations.
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch
import matplotlib.patheffects as path_effects


class VisualGenerator:
    """Generate pedagogical visualizations for math slides"""
    
    # Modern color palette
    BLUE = "#3B82F6"
    PURPLE = "#A855F7"
    GREEN = "#10B981"
    LIGHT_GRAY = "#F3F4F6"
    DARK_GRAY = "#6B7280"
    WHITE = "#FFFFFF"
    
    # Light backgrounds for cards
    BLUE_BG = "#EFF6FF"
    PURPLE_BG = "#FAF5FF"
    GREEN_BG = "#ECFDF5"
    
    def __init__(self, output_dir: Path):
        """
        Initialize VisualGenerator
        
        Args:
            output_dir: Directory to save generated visuals
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_visuals_for_slides(self, slides_path: Path) -> Dict[int, Path]:
        """
        Generate visuals for all slides in a module
        
        Args:
            slides_path: Path to slides.json file
            
        Returns:
            Dictionary mapping slide_number -> visual_path
        """
        # Load slides
        with open(slides_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        slides = data.get('slides', [])
        visual_paths = {}
        
        for i, slide in enumerate(slides, start=1):
            visual_path = self._generate_visual_for_slide(slide, i)
            if visual_path:
                visual_paths[i] = visual_path
        
        return visual_paths
    
    def _generate_visual_for_slide(self, slide: dict, slide_number: int) -> Optional[Path]:
        """
        Generate a visual for a single slide based on its content
        
        Args:
            slide: Slide data
            slide_number: Slide number
            
        Returns:
            Path to generated visual, or None if no visual needed
        """
        # Get content from various fields
        content = slide.get('content', '') or slide.get('audio_transcript', '')
        bullets = '\n'.join(slide.get('bullets', []))
        full_text = (content + ' ' + bullets).lower()
        title = slide.get('title', '').lower()
        
        # Determine what type of visual to create
        if 'prosent' in full_text or '%' in full_text:
            # Check if it's a calculation or conceptual
            if 'av' in full_text and any(char.isdigit() for char in full_text):
                # Percentage calculation (e.g., "20% av 150")
                return self._create_percentage_calculation_visual(slide, slide_number)
            elif 'brøk' in full_text or 'desimal' in full_text:
                # Comparison of representations
                return self._create_comparison_visual(slide, slide_number)
        
        if any(keyword in full_text for keyword in ['steg', 'først', 'deretter', 'så', 'til slutt']):
            # Step-by-step calculation
            if self._has_calculation_steps(full_text):
                return self._create_stepbystep_visual(slide, slide_number)
        
        # No visual needed for this slide
        return None
    
    def _has_calculation_steps(self, content: str) -> bool:
        """Check if content has calculation steps"""
        # Look for mathematical operations
        math_patterns = [r'\d+\s*[+\-×÷]\s*\d+', r'\d+\s*%', r'\d+\s*/\s*\d+']
        for pattern in math_patterns:
            if re.search(pattern, content):
                return True
        return False
    
    def _create_percentage_calculation_visual(self, slide: dict, slide_number: int) -> Path:
        """Create a percentage calculation visual (donut + bars)"""
        content = slide.get('content', '') or slide.get('audio_transcript', '')
        bullets = '\n'.join(slide.get('bullets', []))
        full_text = content + ' ' + bullets
        
        # Try to extract percentage and number from content
        percentage = 20  # default
        total = 150  # default
        
        # Extract numbers from content
        numbers = re.findall(r'\d+', full_text)
        if len(numbers) >= 2:
            # Find the percentage (usually ends with %)
            for i, num_str in enumerate(numbers):
                num = int(num_str)
                # Check if this could be a percentage (0-100)
                if 0 < num <= 100:
                    percentage = num
                    # Find the next larger number for total
                    for next_num in numbers[i+1:]:
                        next_val = int(next_num)
                        if next_val > percentage:
                            total = next_val
                            break
                    break
        
        # Validate
        if percentage <= 0 or percentage > 100:
            percentage = 20
        if total <= 0:
            total = 150
        
        result = int(percentage * total / 100)
        
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6), facecolor=self.LIGHT_GRAY)
        fig.suptitle(f"{percentage}% av {total} = {result}", fontsize=28, fontweight='bold', y=0.98)
        
        # LEFT: Donut chart
        ax1.set_title("Visuell andel", fontsize=20, fontweight='bold', pad=20, color=self.DARK_GRAY)
        sizes = [percentage, 100 - percentage]
        colors = [self.BLUE, '#E5E7EB']
        
        wedges, _ = ax1.pie(
            sizes,
            colors=colors,
            startangle=90,
            wedgeprops={'width': 0.5, 'edgecolor': 'white', 'linewidth': 4}
        )
        
        # Add shadows
        for wedge in wedges:
            wedge.set_path_effects([
                path_effects.SimplePatchShadow(offset=(2, -2), shadow_rgbFace=(0, 0, 0, 0.1), alpha=0.3),
                path_effects.Normal()
            ])
        
        # Center text
        ax1.text(0, 0, f'{percentage}%', fontsize=48, fontweight='bold', 
                 ha='center', va='center', color=self.BLUE)
        ax1.text(0, -0.35, 'av totalen', fontsize=14, 
                 ha='center', va='center', color=self.DARK_GRAY, style='italic')
        
        # Labels
        ax1.text(-0.6, 0.8, f'{percentage}%', fontsize=18, fontweight='bold', color=self.DARK_GRAY)
        ax1.text(0.7, -0.5, f'{100-percentage}%', fontsize=18, fontweight='bold', color=self.DARK_GRAY)
        
        # RIGHT: Bar chart
        ax2.set_title("Numerisk sammenligning", fontsize=20, fontweight='bold', pad=20, color=self.DARK_GRAY)
        
        categories = [f'{percentage}% av {total}', f'Hele ({total})']
        values = [result, total]
        colors_bars = [self.BLUE, '#D1D5DB']
        y_positions = [0, 1]
        
        for val, color, y_pos in zip(values, colors_bars, y_positions):
            # Shadow
            shadow = FancyBboxPatch(
                (2, y_pos - 0.22), val - 2, 0.44,
                boxstyle="round,pad=0.02",
                facecolor=(0, 0, 0, 0.1),
                edgecolor='none',
                zorder=1
            )
            ax2.add_patch(shadow)
            
            # Bar
            bar = FancyBboxPatch(
                (0, y_pos - 0.25), val, 0.5,
                boxstyle="round,pad=0.02",
                facecolor=color,
                edgecolor='white',
                linewidth=2,
                zorder=2
            )
            ax2.add_patch(bar)
            
            # Value label
            ax2.text(val/2, y_pos, str(val), 
                    ha='center', va='center',
                    fontsize=24, fontweight='bold', color=self.WHITE, zorder=3)
        
        ax2.set_yticks(y_positions)
        ax2.set_yticklabels(categories)
        ax2.set_xlim(0, total * 1.2)
        ax2.set_ylim(-0.5, 1.5)
        ax2.grid(False)
        ax2.spines['top'].set_visible(False)
        ax2.spines['right'].set_visible(False)
        ax2.spines['left'].set_visible(False)
        ax2.spines['bottom'].set_visible(True)
        ax2.spines['bottom'].set_color('#D1D5DB')
        ax2.set_xlabel('Verdi', fontsize=14, color=self.DARK_GRAY, labelpad=10)
        ax2.tick_params(axis='y', labelsize=13, colors=self.DARK_GRAY, length=0)
        ax2.tick_params(axis='x', labelsize=11, colors=self.DARK_GRAY)
        
        plt.tight_layout()
        
        output_path = self.output_dir / f"visual_slide_{slide_number}.png"
        plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor=self.LIGHT_GRAY)
        plt.close()
        
        return output_path
    
    def _create_comparison_visual(self, slide: dict, slide_number: int) -> Path:
        """Create a comparison visual (three cards)"""
        fig, ax = plt.subplots(figsize=(14, 5), facecolor=self.LIGHT_GRAY)
        ax.set_xlim(0, 14)
        ax.set_ylim(0, 5)
        ax.axis('off')
        
        ax.text(7, 4.5, "Tre måter å uttrykke samme verdi", 
                fontsize=24, fontweight='bold', ha='center', color=self.DARK_GRAY)
        
        cards = [
            {"x": 2, "value": "50%", "label": "Prosent", "color": self.BLUE, "bg": self.BLUE_BG},
            {"x": 7, "value": "1/2", "label": "Brøk", "color": self.PURPLE, "bg": self.PURPLE_BG},
            {"x": 12, "value": "0,5", "label": "Desimal", "color": self.GREEN, "bg": self.GREEN_BG},
        ]
        
        for i, card in enumerate(cards):
            x = card["x"]
            
            # Shadow
            shadow = FancyBboxPatch(
                (x - 1.48, 1.02), 3, 2.5,
                boxstyle="round,pad=0.2", 
                facecolor=(0, 0, 0, 0.1), edgecolor='none', zorder=1
            )
            ax.add_patch(shadow)
            
            # Card
            box = FancyBboxPatch(
                (x - 1.5, 1), 3, 2.5,
                boxstyle="round,pad=0.2", 
                facecolor=card["bg"], edgecolor=card["color"], linewidth=4, zorder=2
            )
            ax.add_patch(box)
            
            # Value
            ax.text(x, 2.5, card["value"], 
                    fontsize=40, fontweight='bold', ha='center', va='center', 
                    color=card["color"], zorder=3)
            
            # Label
            ax.text(x, 1.4, card["label"], 
                    fontsize=15, ha='center', va='center', 
                    color=self.DARK_GRAY, style='italic', zorder=3)
            
            # Equals sign
            if i < len(cards) - 1:
                next_x = cards[i + 1]["x"]
                mid_x = (x + next_x) / 2
                
                circle_shadow = plt.Circle((mid_x + 0.02, 2.48), 0.4, color=(0, 0, 0, 0.1), zorder=2)
                ax.add_patch(circle_shadow)
                
                circle = plt.Circle((mid_x, 2.5), 0.4, facecolor=self.WHITE, 
                                  edgecolor=self.DARK_GRAY, linewidth=3, zorder=3)
                ax.add_patch(circle)
                ax.text(mid_x, 2.5, "=", 
                        fontsize=28, fontweight='bold', ha='center', va='center', 
                        color=self.DARK_GRAY, zorder=4)
        
        ax.text(7, 0.3, "Alle representerer halvparten (50 av 100)", 
                fontsize=13, ha='center', color=self.DARK_GRAY, style='italic')
        
        plt.tight_layout()
        
        output_path = self.output_dir / f"visual_slide_{slide_number}.png"
        plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor=self.LIGHT_GRAY)
        plt.close()
        
        return output_path
    
    def _create_stepbystep_visual(self, slide: dict, slide_number: int) -> Path:
        """Create a step-by-step calculation visual"""
        content = slide.get('content', '') or slide.get('audio_transcript', '')
        bullets = '\n'.join(slide.get('bullets', []))
        full_text = content + ' ' + bullets
        
        # Try to extract steps from content
        # This is a simplified version - you can enhance this based on actual content
        steps = [
            {"label": "Problem", "text": "20% av 150", "color": self.BLUE},
            {"label": "Omgjør til desimal", "text": "(20 ÷ 100) × 150", "color": self.BLUE},
            {"label": "Forenkle", "text": "0,2 × 150", "color": self.BLUE},
            {"label": "Resultat ✓", "text": "30", "color": self.GREEN},
        ]
        
        fig, ax = plt.subplots(figsize=(10, 12), facecolor=self.LIGHT_GRAY)
        ax.set_xlim(0, 10)
        ax.set_ylim(0, 14)
        ax.axis('off')
        
        ax.text(5, 13, "Utregning steg-for-steg", 
                fontsize=26, fontweight='bold', ha='center', color=self.DARK_GRAY)
        
        y_positions = [10.5, 8, 5.5, 3]
        
        for i, (step, y) in enumerate(zip(steps, y_positions), start=1):
            # Label above box
            if i < len(steps):
                ax.text(5, y + 0.7, step["label"], 
                        fontsize=13, ha='center', va='bottom', 
                        color=self.DARK_GRAY, style='italic')
            
            # Number circle with shadow
            circle_shadow = plt.Circle((1.52, y - 0.02), 0.35, color=(0, 0, 0, 0.15), zorder=2)
            ax.add_patch(circle_shadow)
            circle = plt.Circle((1.5, y), 0.35, color=step["color"], zorder=3)
            ax.add_patch(circle)
            ax.text(1.5, y, str(i), 
                    fontsize=18, fontweight='bold', ha='center', va='center', 
                    color=self.WHITE, zorder=4)
            
            # Box with shadow
            if i == len(steps):
                # Final answer
                shadow_box = FancyBboxPatch(
                    (2.52, y - 0.52), 6, 1,
                    boxstyle="round,pad=0.15", 
                    facecolor=(0, 0, 0, 0.15), edgecolor='none', zorder=1
                )
                ax.add_patch(shadow_box)
                
                box = FancyBboxPatch(
                    (2.5, y - 0.5), 6, 1,
                    boxstyle="round,pad=0.15", 
                    facecolor=step["color"], edgecolor=step["color"], linewidth=3, zorder=2
                )
                ax.add_patch(box)
                ax.text(5.5, y, step["text"], 
                        fontsize=32, fontweight='bold', ha='center', va='center', 
                        color=self.WHITE, zorder=3)
            else:
                shadow_box = FancyBboxPatch(
                    (2.52, y - 0.52), 6, 1,
                    boxstyle="round,pad=0.15", 
                    facecolor=(0, 0, 0, 0.1), edgecolor='none', zorder=1
                )
                ax.add_patch(shadow_box)
                
                box = FancyBboxPatch(
                    (2.5, y - 0.5), 6, 1,
                    boxstyle="round,pad=0.15", 
                    facecolor=self.WHITE, edgecolor=step["color"], linewidth=3, zorder=2
                )
                ax.add_patch(box)
                ax.text(5.5, y, step["text"], 
                        fontsize=20, fontweight='bold', ha='center', va='center', 
                        color=self.DARK_GRAY, zorder=3)
            
            # Arrow to next step
            if i < len(steps):
                next_y = y_positions[i]
                ax.annotate('', xy=(5.5, next_y + 0.6), xytext=(5.5, y - 0.6),
                           arrowprops=dict(arrowstyle='->', lw=4, color=step["color"]))
                
                ax.text(6.5, (y + next_y) / 2, f"Steg {i+1}", 
                        fontsize=11, color=self.DARK_GRAY, style='italic', 
                        ha='left', va='center')
        
        plt.tight_layout()
        
        output_path = self.output_dir / f"visual_slide_{slide_number}.png"
        plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor=self.LIGHT_GRAY)
        plt.close()
        
        return output_path

