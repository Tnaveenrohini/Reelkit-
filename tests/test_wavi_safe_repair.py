import tempfile
import unittest
from pathlib import Path
from scripts.wavi_safe_repair import PATH, HEADER, BEFORE, AFTER, proposal, apply

class SafeRepairTest(unittest.TestCase):
    def test_restores_only_the_previously_approved_guard(self):
        original = HEADER + BEFORE + "  const other=1;\n"
        status, repaired = proposal(original)
        self.assertEqual(status, "repair-available")
        self.assertEqual(repaired, original.replace(BEFORE, AFTER))
        self.assertEqual(proposal(repaired), ("already-present", repaired))

    def test_unknown_or_ambiguous_source_stops(self):
        for source in ("unfamiliar", HEADER + BEFORE * 2, HEADER + BEFORE + "if (typeof M === 'undefined') return;"):
            self.assertEqual(proposal(source), ("unknown-source", source))

    def test_real_entry_point_only_writes_allowlisted_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / PATH
            p.parent.mkdir()
            p.write_text(HEADER + BEFORE)
            sensitive = root / "wr_admin.py"
            sensitive.write_text("unchanged")
            self.assertEqual(apply(root), "repair-available")
            self.assertEqual(p.read_text(), HEADER + AFTER)
            self.assertEqual(apply(root), "already-present")
            self.assertEqual(sensitive.read_text(), "unchanged")
