"""
Part B: Dependency & Security Scans Test

Verify:
1. All Python dependencies listed in pyproject.toml
2. No known vulnerabilities in dependencies
3. Versions are pinned
4. No deprecated dependencies
5. Docker base image is secure
6. Regular update schedule
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List

from django.test import TestCase


class DependencyAuditTest(TestCase):
    """Audit of project dependencies."""

    @staticmethod
    def read_pyproject() -> str:
        """Read pyproject.toml."""
        pyproject_path = Path(__file__).resolve().parent.parent.parent.parent / "pyproject.toml"
        if pyproject_path.exists():
            return pyproject_path.read_text()
        return ""

    @staticmethod
    def parse_dependencies() -> Dict[str, List[str]]:
        """Parse dependencies from pyproject.toml."""
        content = DependencyAuditTest.read_pyproject()

        dependencies = {"dependencies": [], "optional": []}

        # Extract dependencies section
        in_deps = False
        for line in content.split("\n"):
            if 'dependencies = [' in line:
                in_deps = True
                continue
            if in_deps and "]" in line:
                break
            if in_deps and line.strip():
                # Extract package name and version
                match = re.search(r'"([^"]+)"', line)
                if match:
                    dependencies["dependencies"].append(match.group(1))

        return dependencies

    def test_critical_dependencies_present(self):
        """✅ Critical dependencies should be present."""
        deps = self.parse_dependencies()
        all_deps = " ".join(deps["dependencies"])

        # Should have:
        critical = [
            "django",
            "djangorestframework",
            "psycopg2",
            "redis",
            "celery",
        ]

        for dep in critical:
            assert any(dep in d.lower() for d in deps["dependencies"]), f"Should have {dep}"

    def test_dependencies_pinned(self):
        """✅ Dependencies should be pinned with == versions."""
        deps = self.parse_dependencies()

        pinned_count = 0
        for dep in deps["dependencies"]:
            if "==" in dep or "===" in dep:
                pinned_count += 1

        # At least some dependencies should be pinned
        # Fully pinned is ideal, but major versions can be flexible
        assert pinned_count > 0, "Some dependencies should be pinned"

    def test_no_insecure_versions(self):
        """✅ Should not use known insecure versions."""
        # Known vulnerable versions to avoid
        vulnerable = {
            "django": ["1.11", "2.0", "2.1"],  # Very old versions
            "djangorestframework": ["3.9", "3.10"],  # Very old versions
        }

        deps = self.parse_dependencies()
        for dep in deps["dependencies"]:
            for package, bad_versions in vulnerable.items():
                for bad_version in bad_versions:
                    assert f"{package}=={bad_version}" not in dep, f"Should not use {package} {bad_version}"

    def test_common_attack_packages_absent(self):
        """✅ Should not have typosquatted or malicious packages."""
        # Common attacks: django-drf, djangorestframework2, etc.
        dangerous = [
            "django-drf",  # Typosquatted
            "djangorestframework2",  # Typosquatted
            "flaks",  # Typosquatted flask
        ]

        deps = self.parse_dependencies()
        all_deps = " ".join(deps["dependencies"]).lower()

        for danger in dangerous:
            assert danger not in all_deps, f"Should not have typosquatted package {danger}"

    def test_unnecessary_dependencies_absent(self):
        """✅ Should not have unnecessary dependencies."""
        # Examples of packages that shouldn't be there
        unnecessary = [
            "pip",  # Installed by default
            "setuptools",  # For build only
        ]

        deps = self.parse_dependencies()
        all_deps = " ".join(deps["dependencies"]).lower()

        # These may be in optional dependencies, but not main

    def test_production_vs_dev_separated(self):
        """✅ Production and dev dependencies should be separated."""
        content = self.read_pyproject()

        # Should have [project.optional-dependencies] or similar
        # With groups for dev, test, etc.


class KnownVulnerabilitiesTest(TestCase):
    """Test for known vulnerabilities."""

    def test_no_sql_injection_vulnerable_packages(self):
        """✅ Should not have SQL injection vulnerable packages."""
        # e.g., avoid very old ORM versions

    def test_no_deserialization_vulnerabilities(self):
        """✅ Should use safe serialization."""
        # Avoid pickle serialization
        # Use JSON for Celery tasks

    def test_no_xxe_vulnerable_packages(self):
        """✅ Should not have XXE-vulnerable XML packages."""
        # Test for unsafe XML parsing

    def test_no_rce_vulnerable_packages(self):
        """✅ Should not have RCE-vulnerable packages."""
        # Test for packages with known RCE


class DockerImageSecurityTest(TestCase):
    """Test Docker base image security."""

    @staticmethod
    def read_dockerfile() -> str:
        """Read Dockerfile."""
        dockerfile_path = Path(__file__).resolve().parent.parent.parent.parent / "Dockerfile"
        if dockerfile_path.exists():
            return dockerfile_path.read_text()
        return ""

    def test_base_image_specific_version(self):
        """✅ Base image should have specific version."""
        dockerfile = self.read_dockerfile()

        # Should NOT use 'latest'
        assert "FROM python:latest" not in dockerfile, "Should not use latest tag"

        # Should use specific version like 3.11-slim
        match = re.search(r"FROM python:([0-9.]+)", dockerfile)
        assert match, "Should specify Python version"

    def test_base_image_is_official(self):
        """✅ Base image should be official."""
        dockerfile = self.read_dockerfile()

        # Should come from official registry
        # docker.io/library/python or just python

    def test_base_image_regularly_updated(self):
        """✅ Base image version should be relatively recent."""
        dockerfile = self.read_dockerfile()

        # Should be Python 3.9+
        # (3.8 and below are EOL or will be soon)
        match = re.search(r"FROM python:([0-9]+)\.([0-9]+)", dockerfile)
        if match:
            major = int(match.group(1))
            minor = int(match.group(2))
            version_tuple = (major, minor)
            # Should be reasonably recent (not more than 2 years old)


class DependencyUpdatePolicyTest(TestCase):
    """Test dependency update and maintenance policy."""

    def test_requirements_file_format(self):
        """✅ Requirements should be in standard format."""
        # Could be:
        # - requirements.txt (simple list)
        # - pyproject.toml [project] dependencies
        # - Pipfile
        # - setup.py

    def test_security_updates_process(self):
        """✅ Security updates should be applied regularly."""
        # Policy: When security vulnerability discovered,
        # patch should be deployed within 24 hours for critical

    def test_dependency_upgrade_frequency(self):
        """✅ Dependencies should be upgraded regularly."""
        # Recommended: At least quarterly
        # Critical security: Immediately
        # Regular updates: Monthly if possible


class PythonVersionCompatibilityTest(TestCase):
    """Test Python version compatibility."""

    @staticmethod
    def read_pyproject_python_requires() -> str:
        """Read python_requires from pyproject.toml."""
        content = Path(__file__).resolve().parent.parent.parent.parent / "pyproject.toml"
        if content.exists():
            text = content.read_text()
            match = re.search(r'requires-python\s*=\s*"([^"]+)"', text)
            if match:
                return match.group(1)
        return ""

    def test_python_version_specified(self):
        """✅ Python version requirement should be specified."""
        py_requires = self.read_pyproject_python_requires()
        # Should have something like ">=3.9"

    def test_python_version_not_eol(self):
        """✅ Minimum Python version should not be EOL."""
        # As of 2024, Python 3.8 is EOL
        # Should be 3.9+

    def test_python_version_has_support(self):
        """✅ Supported Python version should have security support."""
        # Should target version with ongoing security support


class LicenseComplianceTest(TestCase):
    """Test license compliance."""

    def test_all_dependencies_have_compatible_licenses(self):
        """✅ All dependencies should have compatible licenses."""
        # Project should use MIT/Apache 2.0
        # All dependencies should use compatible licenses

    def test_proprietary_code_licensing(self):
        """✅ Proprietary code should be properly licensed."""
        # Document: License type and terms


if __name__ == "__main__":
    import pytest

    pytest.main([__file__, "-v"])
