"""Each bundled skill has one entry in each edition of the catalog."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class CatalogTest(unittest.TestCase):
    def test_skills_match_catalog(self):
        skills = [p.parent.name for p in (ROOT / "skills").glob("*/SKILL.md")]
        for filename in ("README.md", "README.en.md"):
            with self.subTest(filename=filename):
                text = (ROOT / filename).read_text(encoding="utf-8")
                rows = re.findall(r"^\|\s*\[([^\]]+)\]\((skills/[^)]+)\)", text, re.MULTILINE)
                self.assertCountEqual(rows, [(s, f"skills/{s}/SKILL.md") for s in skills])
