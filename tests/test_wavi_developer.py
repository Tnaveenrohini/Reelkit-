import pytest

from scripts.wavi_developer import build_patch, proposed_file


def test_exact_replacement_is_checked_and_turned_into_a_diff():
    original = "answer = 41\n"
    result = proposed_file('{"find":"41","replace":"42"}', "wr_friend.py", original)
    patch = build_patch(original, result, "wr_friend.py")
    assert "-answer = 41\n+answer = 42\n" in patch
    assert patch.startswith("--- a/wr_friend.py")


@pytest.mark.parametrize("text", ["not json", '{"find":"missing","replace":"b"}',
                                  '{"find":"41","replace":"!"}', '{"find":"","replace":""}'])
def test_bad_or_incomplete_drafts_are_rejected(text):
    with pytest.raises((ValueError, SyntaxError)):
        proposed_file(text, "wr_friend.py", "answer = 41\n")


def test_workflow_and_unrelated_files_are_not_valid_targets():
    with pytest.raises(ValueError, match="outside"):
        build_patch("a\n", "b\n", ".github/workflows/other.yml")


def test_ambiguous_match_is_not_applied():
    with pytest.raises(ValueError, match="exactly one"):
        proposed_file('{"find":"41","replace":"42"}', "wr_friend.py", "a = 41\nb = 41\n")


def test_two_file_proposal_builds_artifact_and_leaves_sources_untouched(tmp_path, monkeypatch):
    import json
    import subprocess
    from scripts import wavi_developer as dev

    monkeypatch.setattr(dev, "ROOT", tmp_path)
    (tmp_path / "public").mkdir()
    originals = {"public/creator-core.js": "function getLimit() { return 8; }\n",
                 "public/creator.js": "const DEFAULT_LIMIT = 8;\n",
                 "public/creator.css": ".creator-card { width:100%; }\n"}
    for name, value in originals.items():
        (tmp_path / name).write_text(value)
    reply = {"summary": "Align the batch limit.",
             "manual_check": "Open batch downloads and verify the limit is 10.",
             "edits": [{"path": "public/creator-core.js", "find": "return 8", "replace": "return 10"},
                       {"path": "public/creator.js", "find": "DEFAULT_LIMIT = 8",
                        "replace": "DEFAULT_LIMIT = 10"}]}
    seen = []
    def model(payload):
        seen.append(payload["messages"][1]["content"])
        return json.dumps(reply)
    monkeypatch.setattr(dev, "model_reply", model)
    dev.generate("Update the default batch limit from 8 to 10.", "creator-tools")
    assert "getLimit" in seen[0] and "DEFAULT_LIMIT" in seen[0]
    output = tmp_path / "wavi-proposal"
    patch = output / "proposal.patch"
    assert (output / "updated-files/public/creator-core.js.txt").read_text().endswith("return 10; }\n")
    assert (output / "updated-files/public/creator.js.txt").read_text() == "const DEFAULT_LIMIT = 10;\n"
    assert "Suggested manual check (not run)" in (output / "REVIEW.md").read_text()
    assert all((tmp_path / name).read_text() == value for name, value in originals.items())
    subprocess.run(["git", "apply", str(patch)], cwd=tmp_path, check=True)
    assert (tmp_path / "public/creator.js").read_text() == "const DEFAULT_LIMIT = 10;\n"


@pytest.mark.parametrize("edits", [
    [{"path": ".github/workflows/wavi-developer.yml", "find": "8", "replace": "10"}],
    [{"path": "public/creator.js", "find": "return 8", "replace": "return 10"}],
    [{"path": "public/creator-core.js", "find": "secret", "replace": "no"}],
    [{"path": "public/creator-core.js", "find": "return 8", "replace": "return 10"},
     {"path": "public/creator-core.js", "find": "8;", "replace": "11;"}],
    [{"path": "public/creator-core.js", "find": "return 8", "replace": "let = ="}],
])
def test_multifile_rejects_out_of_scope_unseen_overlapping_or_invalid_edits(edits):
    import json
    import subprocess
    from scripts.wavi_developer import multi_proposal

    path = "public/creator-core.js"
    source = "function f() { return 8; }\n// secret example\n"
    proposal = {"summary": "Adjust one value.", "manual_check": "Run the batch tool.", "edits": edits}
    with pytest.raises((ValueError, subprocess.CalledProcessError)):
        multi_proposal(json.dumps(proposal), {path: source}, {path: [source.splitlines()[0]]})


def test_large_source_excerpt_picks_relevant_code_within_its_budget():
    from scripts.wavi_developer import excerpts

    source = ("/* filler */\n" * 70 + "function updateCaptionReset() { return true; }\n"
              + "/* filler */\n" * 90)
    snippets = excerpts(source, "Make the caption reset easier to find on mobile.", 460)
    assert any("function updateCaptionReset()" in block for block in snippets)
    assert sum(len(block.encode()) for block in snippets) <= 460
