from wscrap.utils.hashing import content_hash, normalize_text


def test_normalize_collapses_whitespace_and_case():
    a = "Hello   WORLD\n\n\thello"
    assert normalize_text(a) == "hello world hello"


def test_content_hash_stable_across_whitespace_and_case():
    a = "Artificial Intelligence  is   changing\naccounting."
    b = "artificial intelligence is changing accounting."
    assert content_hash(a) == content_hash(b)


def test_content_hash_changes_with_content():
    assert content_hash("one two three") != content_hash("one two four")
