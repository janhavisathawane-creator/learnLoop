"""Test helpers. No test calls a real LLM: FakeProvider stands in for it."""

import json
from pathlib import Path

import pymupdf

FIXTURES = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def make_pdf(pages: list[str]) -> bytes:
    """A real PDF with one page per string ('' gives a blank page)."""
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


class FakeProvider:
    """Returns queued answers in order. An answer that is an Exception is raised instead."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls: list[tuple[str, str]] = []

    def generate(self, system: str, prompt: str) -> str:
        self.calls.append((system, prompt))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer if isinstance(answer, str) else json.dumps(answer)


# The raw model answers behind the two contract fixtures.
HAPPY_RAW = {
    "isSyllabus": True,
    "topics": [
        {"name": "Arrays", "marks": 15, "teachingHours": 3, "estimatedMinutes": 150, "prerequisites": [], "pages": [1]},
        {"name": "Linked Lists", "marks": 15, "teachingHours": 3, "estimatedMinutes": 150,
         "prerequisites": ["Arrays"], "pages": [1]},
        {"name": "Recursion", "marks": 20, "teachingHours": 4, "estimatedMinutes": 200, "prerequisites": [],
         "pages": [2, 1]},
        {"name": "Binary Search", "marks": 20, "teachingHours": 3, "estimatedMinutes": 120,
         "prerequisites": ["arrays"], "pages": [2]},
        {"name": "Trees", "marks": 30, "teachingHours": 6, "estimatedMinutes": 400,
         "prerequisites": ["Recursion", "Linked Lists"], "pages": [2]},
    ],
}

ESTIMATED_RAW = {
    "isSyllabus": True,
    "topics": [
        {"name": "Stacks", "marks": None, "teachingHours": None, "estimatedMinutes": 120,
         "prerequisites": ["Queues"], "pages": [1]},
        {"name": "Queues", "estimatedMinutes": 90, "prerequisites": ["Stacks"], "pages": [1]},
        {"name": "Graphs", "estimatedMinutes": 300, "prerequisites": ["Stacks", "Queues"], "pages": []},
    ],
}

HAPPY_PDF_PAGES = [
    "Data Structures syllabus\nUnit 1: Arrays (15 marks, 3 hours)\nUnit 2: Linked Lists (15 marks, 3 hours)\n"
    "Unit 3: Recursion (20 marks, 4 hours)",
    "Unit 3 continued: recursion trees\nUnit 4: Binary Search (20 marks, 3 hours)\nUnit 5: Trees (30 marks, 6 hours)",
]
