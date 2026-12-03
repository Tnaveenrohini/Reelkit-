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
