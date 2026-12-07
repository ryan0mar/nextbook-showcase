"""
NDLA (Nasjonal Digital Læringsarena) adapter.

Fetches content from NDLA's public API.
"""

import requests
from typing import List, Dict, Any, Optional
from urllib.parse import quote
from pathlib import Path

from . import DataSourceAdapter, ContentArticle, CourseStructure


class NDLAAdapter(DataSourceAdapter):
    """Adapter for NDLA content"""
    
    def __init__(self):
        self.api_base_url = "https://api.ndla.no"
        self.udir_base_url = "https://data.udir.no/kl06/v201906/laereplaner-lk20"
    
    def get_lareplan(self, course_code: str) -> Dict[str, Any]:
        """Fetch læreplan from UDIR"""
        url = f"{self.udir_base_url}/{course_code}.json"
        response = requests.get(url)
        
        if response.status_code != 200:
            raise ValueError(f"Could not fetch læreplan for {course_code}")
        
        return response.json()
    
    def get_course_structure(
        self,
        course_code: str,
        subject_id: str,
        article_dir: Path,
        course_context: str = ""
    ) -> CourseStructure:
        """
        Generate course structure from NDLA articles.

        Uses article breadcrumbs to infer module/submodule hierarchy.
        Course context is used to prioritize modules and enhance metadata.

        Args:
            course_code: Course code (e.g., "MAT1-01")
            subject_id: NDLA subject ID (e.g., "urn:subject:...")
            article_dir: Directory containing article_search.json files
            course_context: Full course context from context file

        Returns:
            CourseStructure with modules and submodules
        """
        import json
        from pathlib import Path
        import re

        # Structure: {module_name: {submodule_name: [article_ids]}}
        structure_dict = {}
        course_name = None
        kompetansemål = []

        # Extract key information from course context
        exam_years = []
        common_topics = {}
        priority_modules = []

        if course_context:
            # Extract exam years from context
            exam_matches = re.findall(r'\b(?:Høst|Vår|H|V)\s*\d{2}\b', course_context)
            exam_years = list(set(exam_matches))

            # Extract common topics (look for patterns like "prosent: 6" or "tall: 6")
            topic_matches = re.findall(r'["\']([^"\']+)["\']\s*[:]\s*(\d+)', course_context)
            for topic, count in topic_matches:
                common_topics[topic.lower()] = int(count)

            # Look for priority modules mentioned in context
            module_section = re.search(r'## 📚 Konseptkart og Sammenhenger.*?### Hovedkonsepter\s*\n(.*?)(?=\n\n|\Z)', course_context, re.DOTALL)
            if module_section:
                priority_modules = [line.strip('- ').strip() for line in module_section.group(1).split('\n') if line.strip().startswith('-')]

        # Module priority based on context and exam frequency
        module_priority = {}
        for module in priority_modules:
            module_priority[module.lower()] = 10  # High priority from context

        # Add priorities based on exam topics
        for topic, freq in common_topics.items():
            if freq > 3:  # High frequency topics
                module_priority[topic] = freq
        
        # Iterate through article directories
        for item in article_dir.iterdir():
            if not item.is_dir():
                continue
            
            # Look for article_search.json
            search_file = item / "article_search.json"
            if not search_file.exists():
                continue
            
            try:
                with open(search_file, "r", encoding="utf-8") as f:
                    search_data = json.load(f)
                
                # Find correct context with matching subject_id
                contexts = search_data.get("contexts", [])
                correct_context = None
                
                for context in contexts:
                    if context.get("rootId") == subject_id:
                        correct_context = context
                        break
                
                if not correct_context:
                    continue
                
                # Extract breadcrumbs [course_name, module_name, submodule_name]
                breadcrumbs = correct_context.get("breadcrumbs", [])
                if len(breadcrumbs) < 3:
                    continue
                
                # Extract course name from first breadcrumb
                if not course_name:
                    course_name = breadcrumbs[0]
                
                module_name = breadcrumbs[1]
                submodule_name = breadcrumbs[2]
                article_id = search_data.get("id", "")
                article_title = search_data.get("title", {}).get("title", "")
                
                # Build structure
                if module_name not in structure_dict:
                    structure_dict[module_name] = {}
                
                if submodule_name not in structure_dict[module_name]:
                    structure_dict[module_name][submodule_name] = []
                
                structure_dict[module_name][submodule_name].append({
                    "id": article_id,
                    "title": article_title,
                    "directory": item.name
                })
                
            except Exception as e:
                print(f"Warning: Could not parse {search_file}: {e}")
                continue
        
        # Convert to CourseStructure format
        modules = []
        for module_name, submodules in structure_dict.items():
            module = {
                "name": module_name,
                "submodules": []
            }
            
            for submodule_name, articles in submodules.items():
                submodule = {
                    "name": submodule_name,
                    "articles": articles
                }
                module["submodules"].append(submodule)
            
            modules.append(module)
        
        # Sort modules by priority if we have priority information
        if module_priority:
            modules.sort(key=lambda m: module_priority.get(m["name"].lower(), 0), reverse=True)

        return CourseStructure(
            course_code=course_code,
            course_name=course_name or "Unknown Course",
            modules=modules,
            kompetansemål=kompetansemål,  # Will be filled from UDIR læreplan
            metadata={
                "source": "ndla",
                "subject_id": subject_id,
                "article_count": sum(len(sm["articles"]) for m in modules for sm in m["submodules"]),
                "module_count": len(modules),
                "context_used": bool(course_context)
            },
            course_context=course_context,
            exam_years=exam_years,
            common_topics=common_topics
        )
    
    def get_content(self, topic: str, max_articles: int = 100) -> List[ContentArticle]:
        """Fetch articles from NDLA"""
        encoded_topic = quote(topic)
        url = f"{self.api_base_url}/search-api/v1/search"
        params = {
            "query": encoded_topic,
            "page-size": max_articles
        }
        
        response = requests.get(url, params=params)
        response.raise_for_status()
        
        data = response.json()
        articles = []
        
        for result in data.get("results", []):
            article = ContentArticle(
                id=str(result.get("id")),
                title=result.get("title", {}).get("title", ""),
                content=result.get("content", {}).get("content", ""),
                source="ndla",
                metadata={
                    "contexts": result.get("contexts", []),
                    "url": result.get("url", ""),
                }
            )
            articles.append(article)
        
        return articles
    
    def validate_source(self) -> bool:
        """Validate that NDLA API is accessible"""
        try:
            response = requests.get(f"{self.api_base_url}/search-api/v1/search?page-size=1")
            return response.status_code == 200
        except Exception:
            return False
    
    def find_subject_id(self, course_name: str) -> Optional[str]:
        """
        Find NDLA subject ID for a given course name.
        
        Returns the subject URN (e.g., "urn:subject:...")
        """
        # Search for "Årsplaner i [course_name]" article
        encoded_name = quote(f"Årsplaner i {course_name}")
        url = f"{self.api_base_url}/search-api/v1/search"
        params = {
            "query": encoded_name,
            "page-size": 10
        }
        
        response = requests.get(url, params=params)
        response.raise_for_status()
        
        data = response.json()
        results = data.get("results", [])
        
        if not results:
            return None
        
        # Look for article with correct breadcrumbs structure
        for result in results:
            contexts = result.get("contexts", [])
            for context in contexts:
                breadcrumbs = context.get("breadcrumbs", [])
                if len(breadcrumbs) >= 2 and breadcrumbs[1] == "Om faget":
                    subject_id = context.get("rootId", "")
                    if subject_id.startswith("urn:subject:"):
                        return subject_id
        
        return None
    
    def get_articles_by_subject_id(
        self, 
        subject_id: str, 
        max_articles: int = 1000
    ) -> List[ContentArticle]:
        """Fetch all articles for a specific subject ID"""
        url = f"{self.api_base_url}/search-api/v1/search"
        params = {
            "subjects": subject_id,
            "page-size": max_articles
        }
        
        response = requests.get(url, params=params)
        response.raise_for_status()
        
        data = response.json()
        articles = []
        
        for result in data.get("results", []):
            article = ContentArticle(
                id=str(result.get("id")),
                title=result.get("title", {}).get("title", ""),
                content="",  # Will fetch full content separately
                source="ndla",
                metadata={
                    "contexts": result.get("contexts", []),
                    "url": result.get("url", ""),
                }
            )
            articles.append(article)
        
        return articles
    
    def get_article_by_id(self, article_id: str) -> Dict[str, Any]:
        """
        Fetch full article content by ID.
        
        Args:
            article_id: NDLA article ID
            
        Returns:
            Full article data including content
        """
        url = f"{self.api_base_url}/article-api/v2/articles/{article_id}"
        params = {"language": "nb"}
        
        response = requests.get(url, params=params)
        response.raise_for_status()
        
        return response.json()
    
    def download_article_content(
        self,
        article_id: str,
        article_dir: Path
    ) -> None:
        """
        Download and save article content (both search metadata and full content).
        
        Args:
            article_id: NDLA article ID
            article_dir: Directory to save article files
        """
        import json
        
        article_dir.mkdir(parents=True, exist_ok=True)
        
        # Fetch search metadata (includes breadcrumbs)
        search_url = f"{self.api_base_url}/search-api/v1/search"
        search_params = {"ids": article_id, "page-size": 1}
        search_response = requests.get(search_url, params=search_params)
        search_response.raise_for_status()
        search_data = search_response.json()
        
        # Save search metadata
        if search_data.get("results"):
            with open(article_dir / "article_search.json", "w", encoding="utf-8") as f:
                json.dump(search_data["results"][0], f, indent=2, ensure_ascii=False)
        
        # Fetch full article content
        article_data = self.get_article_by_id(article_id)
        
        # Save full article
        with open(article_dir / "article.json", "w", encoding="utf-8") as f:
            json.dump(article_data, f, indent=2, ensure_ascii=False)
        
        # Create HTML version for easier reading
        html_content = self._article_to_html(article_data, search_data.get("results", [{}])[0])
        with open(article_dir / "article.html", "w", encoding="utf-8") as f:
            f.write(html_content)
    
    def _article_to_html(self, article: Dict[str, Any], search_meta: Dict[str, Any]) -> str:
        """Convert article JSON to readable HTML."""
        title = article.get("title", {}).get("title", "Untitled")
        intro = article.get("introduction", {}).get("introduction", "")
        content = article.get("content", {}).get("content", "")
        
        html = f"""<!DOCTYPE html>
<html lang="nb">
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
    <style>
        body {{ font-family: Arial, sans-serif; max-width: 800px; margin: 40px auto; padding: 20px; }}
        h1 {{ color: #333; }}
        .intro {{ font-style: italic; background: #f5f5f5; padding: 15px; margin: 20px 0; }}
        .content {{ line-height: 1.6; }}
    </style>
</head>
<body>
    <h1>{title}</h1>
    <div class="intro">{intro}</div>
    <div class="content">{content}</div>
</body>
</html>"""
        
        return html

