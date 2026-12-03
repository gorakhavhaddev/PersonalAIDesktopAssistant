"""Pure-Python AIML (Artificial Intelligence Markup Language) interpreter.

Supports standard AIML 1.0/2.0 tags used in conversational knowledge bases:
- <aiml>, <category>, <pattern>, <template>
- Wildcards: * and _
- <star/> / <star index="n"/>
- <random><li>...</li></random>
- <srai>...</srai> recursive pattern redirection
- <set name="...">...</set> and <get name="..."/>
"""

from __future__ import annotations

import random
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from Backend.Config import AIML_DIR, Config


@dataclass
class AIMLCategory:
    pattern: str
    regex: re.Pattern[str]
    priority: int
    template: ET.Element


def _normalize_input(text: str) -> str:
    cleaned = re.sub(r"[^\w\s'*_]", " ", text.upper())
    return re.sub(r"\s+", " ", cleaned).strip()


def _compile_pattern(pattern: str) -> tuple[re.Pattern[str], int]:
    tokens = _normalize_input(pattern).split()
    regex_parts: list[str] = ["^"]
    priority = 0

    for idx, token in enumerate(tokens):
        if idx > 0:
            regex_parts.append(r"\s+")
        if token == "_":
            regex_parts.append(r"(.+?)")
            priority += 2
        elif token == "*":
            regex_parts.append(r"(.+?)")
            priority += 1
        else:
            regex_parts.append(re.escape(token))
            priority += 10

    regex_parts.append("$")
    return re.compile("".join(regex_parts), re.IGNORECASE), priority


class AIMLEngine:
    """Lightweight AIML interpreter for rule-based NLU & conversational fallback."""

    def __init__(self, aiml_dir: Path | None = None) -> None:
        self.aiml_dir = aiml_dir or AIML_DIR
        self.categories: list[AIMLCategory] = []
        self.variables: dict[str, str] = {
            "botname": Config.ASSISTANT_NAME,
            "username": Config.USER_NAME,
        }
        self.load_all()

    def load_all(self) -> None:
        """Load all .aiml files from the configured AIML directory."""
        self.categories.clear()
        if not self.aiml_dir.exists():
            return
        for aiml_file in sorted(self.aiml_dir.glob("*.aiml")):
            self.load_file(aiml_file)
        # Sort highest specificity first
        self.categories.sort(key=lambda c: c.priority, reverse=True)

    def load_file(self, path: Path) -> None:
        """Parse an AIML XML file into compiled pattern categories."""
        tree = ET.parse(path)
        root = tree.getroot()
        for cat in root.findall("category"):
            pat_el = cat.find("pattern")
            tpl_el = cat.find("template")
            if pat_el is None or tpl_el is None:
                continue
            pat_text = "".join(pat_el.itertext()).strip()
            if not pat_text:
                continue
            regex, priority = _compile_pattern(pat_text)
            self.categories.append(
                AIMLCategory(
                    pattern=pat_text,
                    regex=regex,
                    priority=priority,
                    template=tpl_el,
                )
            )

    def respond(self, user_input: str, _depth: int = 0) -> str | None:
        """Match user input against loaded AIML categories and render template."""
        if _depth > 5:
            return None
        normalized = _normalize_input(user_input)
        if not normalized:
            return None

        for cat in self.categories:
            match = cat.regex.match(normalized)
            if match:
                stars = [s.strip() for s in match.groups()]
                rendered = self._render_element(cat.template, stars, _depth)
                return re.sub(r"\s+", " ", rendered).strip()
        return None

    def _render_element(
        self, element: ET.Element, stars: list[str], depth: int
    ) -> str:
        parts: list[str] = []
        if element.text:
            parts.append(element.text)

        for child in element:
            tag = child.tag.lower()
            if tag == "star":
                index = int(child.attrib.get("index", "1")) - 1
                if 0 <= index < len(stars):
                    parts.append(stars[index].lower())
            elif tag == "random":
                items = child.findall("li")
                if items:
                    chosen = random.choice(items)
                    parts.append(self._render_element(chosen, stars, depth))
            elif tag == "srai":
                target = self._render_element(child, stars, depth).strip()
                redirected = self.respond(target, depth + 1)
                if redirected:
                    parts.append(redirected)
            elif tag == "set":
                name = child.attrib.get("name", "").lower()
                val = self._render_element(child, stars, depth).strip()
                if name:
                    self.variables[name] = val
                parts.append(val)
            elif tag == "get":
                name = child.attrib.get("name", "").lower()
                parts.append(self.variables.get(name, ""))
            elif tag == "think":
                self._render_element(child, stars, depth)
            else:
                parts.append(self._render_element(child, stars, depth))

            if child.tail:
                parts.append(child.tail)

        return "".join(parts)
