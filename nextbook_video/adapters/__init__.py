"""
Data source adapters for course content.

Supports pluggable data sources: NDLA, textbooks, custom content, etc.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
from dataclasses import dataclass


@dataclass
class ContentArticle:
    """Represents a single article or content piece"""
    id: str
    title: str
    content: str
    source: str
    metadata: Dict[str, Any]


@dataclass
class CourseStructure:
    """Represents the hierarchical structure of a course"""
    course_code: str
    course_name: str
    modules: List[Dict[str, Any]]
    kompetansemål: List[str]
    metadata: Dict[str, Any]
    course_context: str = ""  # Full course context from context file
    exam_years: List[str] = None  # Available exam years
    common_topics: Dict[str, int] = None  # Topic frequency from exams


class DataSourceAdapter(ABC):
    """Abstract base class for data source adapters"""
    
    @abstractmethod
    def get_lareplan(self, course_code: str) -> Dict[str, Any]:
        """Fetch the official læreplan from UDIR"""
        pass
    
    @abstractmethod
    def get_course_structure(self, course_code: str) -> CourseStructure:
        """Generate course structure from data source"""
        pass
    
    @abstractmethod
    def get_content(self, topic: str, max_articles: int = 100) -> List[ContentArticle]:
        """Fetch content articles for a given topic"""
        pass
    
    @abstractmethod
    def validate_source(self) -> bool:
        """Validate that the data source is accessible"""
        pass

