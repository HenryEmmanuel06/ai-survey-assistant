"""Domain allowlist enforcement tests."""
import pytest

from app.automation.domain_guard import DomainGuard
from app.core.errors import ForbiddenDomainError


@pytest.fixture
def guard():
    return DomainGuard()


class TestAllowlist:
    def test_localhost_allowed(self, guard):
        assert guard.is_allowed("http://localhost:3000/mock-survey/1")
        assert guard.assert_allowed("http://localhost/a") == "localhost"

    def test_127_allowed(self, guard):
        assert guard.is_allowed("http://127.0.0.1:8000/health")

    def test_external_domain_blocked(self, guard):
        assert not guard.is_allowed("https://www.prolific.com/studies")
        with pytest.raises(ForbiddenDomainError):
            guard.assert_allowed("https://evil.example.com/x")

    def test_subdomain_not_allowed(self, guard):
        # 'localhost' must not match 'notlocalhost.com' or 'localhost.evil.com'
        assert not guard.is_allowed("https://notlocalhost.com/")
        assert not guard.is_allowed("https://localhost.evil.com/")

    def test_non_http_schemes_blocked(self, guard):
        assert not guard.is_allowed("javascript:alert(1)")
        assert not guard.is_allowed("file:///etc/passwd")
        assert not guard.is_allowed("ftp://localhost/x")

    def test_bare_domain_allowed(self, guard):
        assert guard.is_allowed("localhost/page")

    def test_extra_domains_extend_allowlist(self):
        g = DomainGuard(extra_domains=["staging.example.com"])
        assert g.is_allowed("https://staging.example.com/survey")
        assert not g.is_allowed("https://other.example.com/")

    def test_case_insensitive(self, guard):
        assert guard.is_allowed("HTTP://LOCALHOST:3000/x")
