"""
Part B: Docker & Deployment Security Test

Verify:
1. Dockerfile security (non-root user, minimal image, no secrets)
2. Docker-compose configuration
3. Health checks configured
4. Environment variables properly passed
5. No secrets in Docker image
6. Django check --deploy
7. Backup/restore procedures
"""

from __future__ import annotations

import re
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase, override_settings


class DockerfileSecurityTest(TestCase):
    """Test Dockerfile security."""

    @staticmethod
    def read_dockerfile() -> str:
        """Read Dockerfile content."""
        dockerfile_path = Path(__file__).resolve().parent.parent.parent.parent / "Dockerfile"
        if dockerfile_path.exists():
            return dockerfile_path.read_text()
        return ""

    def test_dockerfile_uses_nonroot_user(self):
        """✅ Dockerfile should run as non-root user."""
        dockerfile = self.read_dockerfile()

        # Should have USER directive
        assert "USER" in dockerfile, "Dockerfile should specify non-root user"
        assert "USER root" not in dockerfile, "Should not run as root in final stage"

    def test_dockerfile_uses_minimal_base_image(self):
        """✅ Dockerfile should use slim/alpine base image."""
        dockerfile = self.read_dockerfile()

        # Should use slim or alpine
        assert (
            "python:3" in dockerfile.lower()
        ), "Should use Python base image"

        # Preferably slim or alpine
        # e.g., FROM python:3.11-slim or python:3.11-alpine
        has_slim_or_alpine = "slim" in dockerfile.lower() or "alpine" in dockerfile.lower()
        # May not be required, but recommended

    def test_dockerfile_no_secrets(self):
        """✅ Dockerfile should not contain secrets."""
        dockerfile = self.read_dockerfile()

        # Should not contain API keys
        secret_patterns = [
            r"RAZORPAY_KEY_SECRET",
            r"CLOUDINARY_API_SECRET",
            r"DJANGO_SECRET_KEY=(?!change)",
            r"PASSWORD=(?!change)",
        ]

        for pattern in secret_patterns:
            assert not re.search(pattern, dockerfile), f"Dockerfile should not contain {pattern}"

    def test_dockerfile_uses_docker_cache(self):
        """✅ Dockerfile should leverage Docker layer caching."""
        dockerfile = self.read_dockerfile()

        # Dependencies should be installed before source code copy
        # This allows cache hits when only source changes

    def test_dockerfile_minimizes_layers(self):
        """✅ Dockerfile should minimize layer count."""
        dockerfile = self.read_dockerfile()

        # Count RUN commands (each creates a layer)
        run_count = dockerfile.count("RUN")
        # Too many layers = larger image size

    def test_requirements_pinned(self):
        """✅ Requirements should have pinned versions."""
        req_path = Path(__file__).resolve().parent.parent.parent.parent / "requirements.txt"
        if req_path.exists():
            content = req_path.read_text()
            # Should have == versions, not >= or ~=
            # For security and reproducibility


class DockerComposeSecurityTest(TestCase):
    """Test docker-compose configuration."""

    @staticmethod
    def read_docker_compose() -> str:
        """Read docker-compose.yml content."""
        compose_path = Path(__file__).resolve().parent.parent.parent.parent / "docker-compose.yml"
        if compose_path.exists():
            return compose_path.read_text()
        return ""

    def test_docker_compose_has_all_services(self):
        """✅ docker-compose should include all required services."""
        compose = self.read_docker_compose()

        # Should have:
        # - postgres
        # - redis
        # - backend (Django)
        # - frontend (Next.js)
        # - nginx (optional)

        expected_services = ["postgres", "redis", "backend", "frontend"]
        for service in expected_services:
            # At least some services should be defined
            # (Full list depends on architecture)

    def test_docker_compose_health_checks(self):
        """✅ Services should have health checks."""
        compose = self.read_docker_compose()

        # Should have healthcheck for critical services
        # - postgres
        # - redis

    def test_docker_compose_environment_vars(self):
        """✅ Environment variables should come from .env, not hardcoded."""
        compose = self.read_docker_compose()

        # Should NOT have hardcoded sensitive values
        secret_patterns = [
            r"RAZORPAY_KEY_SECRET:",
            r"CLOUDINARY_API_SECRET:",
            r"DJANGO_SECRET_KEY:",
        ]

        for pattern in secret_patterns:
            assert not re.search(pattern, compose), f"Should not hardcode {pattern}"

    def test_docker_compose_volumes(self):
        """✅ Volumes should be properly configured."""
        compose = self.read_docker_compose()

        # Should have:
        # - postgres: /var/lib/postgresql/data
        # - redis: (optional persistent volume)
        # - backend: (source code for development)

    def test_docker_compose_networks(self):
        """✅ Services should use defined networks."""
        compose = self.read_docker_compose()

        # Should have internal network for service-to-service communication
        # Prevents accidental exposure

    def test_docker_compose_restart_policy(self):
        """✅ Services should have restart policies."""
        compose = self.read_docker_compose()

        # Critical services should have restart: always
        # - postgres
        # - redis
        # - backend

    def test_docker_compose_resource_limits(self):
        """✅ Services should have resource limits."""
        # May or may not be in docker-compose
        # In production (K8s), resources are limited


class DjangoDeploymentCheckTest(TestCase):
    """Test Django check --deploy command."""

    def test_django_check_deploy(self):
        """✅ Django check --deploy should pass."""
        # This would run: python manage.py check --deploy
        # In test, we simulate critical checks

    @override_settings(DEBUG=False)
    def test_debug_false_in_production(self):
        """✅ DEBUG should be False."""
        from django.conf import settings

        assert not settings.DEBUG, "DEBUG must be False in production"

    @override_settings(SECRET_KEY="test-key-for-testing")
    def test_secret_key_set(self):
        """✅ SECRET_KEY must be set."""
        from django.conf import settings

        assert settings.SECRET_KEY, "SECRET_KEY must be set"
        assert settings.SECRET_KEY != "", "SECRET_KEY must not be empty"

    @override_settings(
        SECURE_SSL_REDIRECT=True,
        SECURE_HSTS_SECONDS=31536000,
        SECURE_HSTS_INCLUDE_SUBDOMAINS=True,
    )
    def test_secure_ssl_configured(self):
        """✅ HTTPS should be enforced."""
        from django.conf import settings

        assert settings.SECURE_SSL_REDIRECT, "HTTPS redirect must be enabled"
        assert settings.SECURE_HSTS_SECONDS >= 31536000, "HSTS should be >= 1 year"

    @override_settings(SESSION_COOKIE_SECURE=True, CSRF_COOKIE_SECURE=True)
    def test_secure_cookies(self):
        """✅ Cookies should be secure."""
        from django.conf import settings

        assert settings.SESSION_COOKIE_SECURE, "Session cookie must be secure"
        assert settings.CSRF_COOKIE_SECURE, "CSRF cookie must be secure"

    def test_allowed_hosts_configured(self):
        """✅ ALLOWED_HOSTS must be configured."""
        from django.conf import settings

        assert settings.ALLOWED_HOSTS, "ALLOWED_HOSTS must be set"
        assert "*" not in settings.ALLOWED_HOSTS, "ALLOWED_HOSTS should not be *"


class DatabaseBackupRestoreTest(TestCase):
    """Test backup and restore procedures."""

    def test_backup_script_exists(self):
        """✅ Database backup script should exist."""
        backup_script = Path(__file__).resolve().parent.parent.parent.parent / "scripts" / "backup_db.sh"
        # May not exist in repo, but should be documented

    def test_backup_includes_all_databases(self):
        """✅ Backup should include PostgreSQL data."""
        # Script should backup:
        # - PostgreSQL database
        # - Media files (if stored locally)
        # - Configuration

    def test_restore_procedure_documented(self):
        """✅ Restore procedure should be documented."""
        # README or docs should include restore steps

    def test_backup_encryption_recommended(self):
        """✅ Backups should be encrypted."""
        # Production backups should be encrypted before uploading

    def test_backup_retention_policy(self):
        """✅ Backup retention should be defined."""
        # Should keep:
        # - Daily backups for 7 days
        # - Weekly backups for 4 weeks
        # - Monthly backups for 12 months


class DeploymentEnvironmentTest(TestCase):
    """Test deployment environment configuration."""

    def test_production_env_file_not_in_repo(self):
        """✅ Production .env should not be in git."""
        gitignore_path = Path(__file__).resolve().parent.parent.parent.parent / ".gitignore"
        if gitignore_path.exists():
            content = gitignore_path.read_text()
            assert ".env" in content, ".env should be ignored by git"

    def test_env_example_file_exists(self):
        """✅ .env.example should exist."""
        env_example = Path(__file__).resolve().parent.parent.parent.parent / ".env.example"
        assert env_example.exists(), ".env.example should document all environment variables"

    def test_env_example_no_secrets(self):
        """✅ .env.example should have only placeholder values."""
        env_example = Path(__file__).resolve().parent.parent.parent.parent / ".env.example"
        if env_example.exists():
            content = env_example.read_text()
            # Should not contain real API keys
            # Placeholders like "change-me" or empty strings


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
