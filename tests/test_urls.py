from wscrap.utils.urls import canonicalize, domain_of, is_valid_http_url


def test_canonicalize_strips_fragment_and_sorts_query():
    u = "HTTPS://Example.com/Path?b=2&a=1#section"
    c = canonicalize(u)
    assert "#" not in c
    assert c.startswith("https://example.com/")
    assert "a=1" in c and "b=2" in c


def test_domain_of_handles_subdomains():
    assert domain_of("https://www.journalofaccountancy.com/foo") == "journalofaccountancy.com"
    assert domain_of("https://sub.arxiv.org/abs/1234") == "arxiv.org"


def test_is_valid_http_url():
    assert is_valid_http_url("https://example.com")
    assert not is_valid_http_url("mailto:a@b.com")
    assert not is_valid_http_url("not a url")
