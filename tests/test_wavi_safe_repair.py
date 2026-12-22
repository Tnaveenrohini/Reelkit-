import tempfile
import subprocess
import shutil
import unittest
from pathlib import Path
from scripts.wavi_safe_repair import PATH, HEADER, BEFORE, AFTER, proposal, apply, apply_all, admin_proposal, ADMIN_PATH, ADMIN_REPLACEMENTS, BROWSER_PATH, browser_proposal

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


    def test_admin_recipe_exact_and_idempotent(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / ADMIN_PATH).read_text()
        status, repaired = admin_proposal(source)
        self.assertIn(status, ("repair-available", "already-present"))
        self.assertEqual(admin_proposal(repaired), ("already-present", repaired))
        self.assertNotIn("onclick:()=>mark(m)", repaired)
        self.assertIn("Confirm sent", repaired)
        self.assertIn("Confirm that you already sent this reply", repaired)

    def test_admin_recipe_refuses_partial_or_unknown_source(self):
        before, after = ADMIN_REPLACEMENTS[0]
        for unfamiliar in ("unrelated", before, after, before + before):
            self.assertEqual(admin_proposal(unfamiliar), ("unknown-source", unfamiliar))

    def test_all_recipes_do_not_write_outside_allowlist(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            p = tmp / PATH
            p.parent.mkdir()
            p.write_text(HEADER + BEFORE)
            admin = tmp / ADMIN_PATH
            admin.parent.mkdir()
            admin.write_text((root / ADMIN_PATH).read_text())
            browser = tmp / BROWSER_PATH
            browser.write_bytes((root / BROWSER_PATH).read_bytes())
            unrelated = tmp / "wr_admin.py"
            unrelated.write_text("do not touch")
            before = admin.read_bytes()
            result = apply_all(tmp, check=True)
            self.assertEqual(admin.read_bytes(), before)
            self.assertEqual(result[PATH], "repair-available")
            self.assertEqual(apply_all(tmp), result)
            self.assertEqual(apply_all(tmp), {PATH:"already-present", ADMIN_PATH:"already-present", BROWSER_PATH:"already-present"})
            self.assertEqual(unrelated.read_text(), "do not touch")

    def test_browser_recipe_exact_and_idempotent(self):
        source = (Path(__file__).resolve().parents[1] / BROWSER_PATH).read_text()
        status, repaired = browser_proposal(source)
        self.assertIn(status, ("repair-available", "already-present"))
        self.assertEqual(browser_proposal(repaired), ("already-present", repaired))
        self.assertNotIn("e.target.closest", repaired)
        self.assertEqual(browser_proposal("unrelated"), ("unknown-source", "unrelated"))

    @unittest.skipUnless(shutil.which("node"), "Node required for DOM regression")
    def test_inaccessible_or_non_element_event_target_is_safe(self):
        source = (Path(__file__).resolve().parents[1] / BROWSER_PATH).read_text()
        _, candidate = browser_proposal(source)
        lookup = next(line for line in candidate.splitlines() if line.startswith("const eventTargetClosest="))
        # Like Firefox's inaccessible event target: even accessing closest throws.
        js = lookup + """
const assert=require('node:assert/strict');
const inaccessible={get closest(){throw new Error('Permission denied to access property closest')}};
const event={get target(){throw Object.assign(new Error('Blocked'),{name:'SecurityError'})}};
assert.equal(eventTargetClosest({target:inaccessible},'.menu'),null);
assert.equal(eventTargetClosest(event,'.menu'),null);
assert.equal(eventTargetClosest({target:null},'.menu'),null);
assert.equal(eventTargetClosest({target:{}},'.menu'),null);
const target={closest(sel){assert.equal(sel,'.menu');return this}};
assert.equal(eventTargetClosest({target},'.menu'),target);
assert.throws(()=>eventTargetClosest({target:{closest(){throw new Error('unexpected')}}},'.menu'),/unexpected/);
"""
        subprocess.run(["node", "-e", js], check=True)
