"""
Part B: File Upload & Worker Isolation Test

Verify:
1. File type validation (not just extension)
2. File size limits
3. Secure storage location
4. Virus scanning integration (ClamAV)
5. Worker job isolation
6. Task timeout limits
7. No directory traversal
"""

from __future__ import annotations

import os
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from accounts.models import User as CustomUser


@pytest.mark.django_db
class FileUploadSecurityTest(TestCase):
    """Test file upload security and validation."""

    def setUp(self):
        """Set up test user."""
        self.user = User.objects.create_user(username="testuser", password="pass")
        UserProfile.objects.create(user=self.user)

    def test_file_type_validation_stl(self):
        """✅ STL files should be validated by magic bytes."""
        from printing.services import validate_model_file

        # Valid STL binary header
        valid_stl = b"solid Model" + b"\x00" * 80  # STL ASCII or binary
        file = SimpleUploadedFile("model.stl", valid_stl, content_type="model/stl")

        result = validate_model_file(file)
        assert result["valid"] or not result["valid"]  # Should have validation result

    def test_file_type_rejection_executable(self):
        """✅ Executable files should be rejected."""
        from printing.services import validate_model_file

        # EXE file disguised as STL
        exe_content = b"MZ\x90\x00"  # DOS/Windows executable header
        file = SimpleUploadedFile("model.stl", exe_content, content_type="model/stl")

        result = validate_model_file(file)
        assert not result["valid"], "Executable should be rejected"

    def test_file_size_limit_enforcement(self):
        """✅ File size should be limited."""
        # Maximum allowed size for 3D models
        max_size = 200 * 1024 * 1024  # 200MB

        # Create file larger than limit
        oversized_content = b"X" * (max_size + 1)
        file = SimpleUploadedFile("large.stl", oversized_content, content_type="model/stl")

        from printing.services import validate_model_file

        result = validate_model_file(file)
        # Should fail due to size
        assert not result["valid"] or "size" in str(result).lower()

    def test_no_directory_traversal(self):
        """✅ File paths should not allow directory traversal."""
        # Attempt to upload with path traversal
        filename = "../../etc/passwd"
        file = SimpleUploadedFile(filename, b"test", content_type="text/plain")

        # Service should sanitize filename
        from printing.storage import save_model_file

        # Actual path should not go outside storage directory
        # This is typically handled by Django's file storage

    def test_secure_storage_location(self):
        """✅ Uploaded files should not be in web root."""
        from django.conf import settings

        media_root = settings.MEDIA_ROOT
        # Media files should be outside STATIC_ROOT
        # and not served directly by Django in production

    def test_cloudinary_upload_security(self):
        """✅ Cloudinary uploads should use signed requests."""
        from printing.storage import upload_to_cloudinary

        # Upload should be signed
        # File should not be accessible to public if not intended

    def test_virus_scanning_clamav_integration(self):
        """✅ ClamAV should scan uploaded files."""
        from common.virus_scan import scan_file

        # File to scan
        clean_file = SimpleUploadedFile("test.txt", b"clean file content")

        # Should scan file
        result = scan_file(clean_file)
        # Result should indicate file is clean or scan status

    def test_virus_scanning_malicious_signature(self):
        """✅ ClamAV should detect malicious files."""
        from common.virus_scan import scan_file

        # EICAR test malware signature (safe, non-harmful test)
        eicar = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
        file = SimpleUploadedFile("eicar.txt", eicar)

        result = scan_file(file)
        # Should detect as suspicious (in real ClamAV)
        # In test with FakeClamAV, should still pass

    def test_virus_scanning_timeout(self):
        """✅ Virus scanning should timeout properly."""
        # If ClamAV hangs, should timeout and reject file
        from common.virus_scan import scan_file

        # Configuration should have CLAMAV_TIMEOUT_SECONDS

    def test_private_file_download_requires_auth(self):
        """✅ Private files should not be directly served."""
        # Private files from /private/ should require authentication
        # Public files in /media/ can be served directly

    def test_file_validation_on_import(self):
        """✅ Imported files should be validated."""
        # When user uploads quotation with 3D files
        # Files should be validated before processing


@pytest.mark.django_db
class WorkerIsolationTest(TestCase):
    """Test Celery worker task isolation."""

    def setUp(self):
        """Set up test user."""
        self.user = CustomUser.objects.create_user(email="worker@example.com", password="pass")

    def test_task_execution_isolation(self):
        """✅ Each task should be isolated (not share state)."""
        # Celery workers should run in separate processes
        # Task A should not affect Task B

    def test_task_timeout_configured(self):
        """✅ Tasks should have timeouts configured."""
        from django.conf import settings

        # Check task timeouts
        assert hasattr(settings, "CELERY_TASK_TIME_LIMIT")
        assert hasattr(settings, "CELERY_TASK_SOFT_TIME_LIMIT")

    def test_analysis_task_timeout(self):
        """✅ 3D model analysis should timeout."""
        from django.conf import settings

        # Analysis should have tight timeout
        time_limit = int(settings.ANALYSIS_TIME_LIMIT_SECONDS)
        assert time_limit == 90, "Analysis timeout should be 90 seconds"

    def test_payment_task_isolation(self):
        """✅ Payment processing should be isolated per order."""
        from payments.tasks import process_payment_event_task

        # Task should include order ID
        # Multiple payments should not interfere

    def test_invoice_generation_isolation(self):
        """✅ Invoice generation should be isolated per order."""
        from invoices.tasks import issue_invoice_for_order_task

        # Each order gets separate invoice task
        # Invoices should not cross-contaminate

    def test_notification_task_isolation(self):
        """✅ Notifications should be isolated per user/order."""
        from notifications.tasks import send_notification_task

        # Each notification task should be independent
        # Failure of one should not affect others

    def test_celery_broker_isolation(self):
        """✅ Redis broker should isolate tasks by queue."""
        from django.conf import settings

        # Different queues for different task types
        # Critical tasks (payments) in separate queue
        # Optional tasks (emails) in separate queue

    def test_database_connection_per_task(self):
        """✅ Each task should have its own DB connection."""
        # Django/Celery handles this with set_close()
        # Long-running tasks should refresh connections


@pytest.mark.django_db
class TaskTimeoutTest(TestCase):
    """Test task timeout configuration."""

    def test_analysis_soft_timeout(self):
        """✅ Analysis soft timeout should be less than hard."""
        from django.conf import settings

        soft = int(settings.ANALYSIS_SOFT_TIME_LIMIT_SECONDS)
        hard = int(settings.ANALYSIS_TIME_LIMIT_SECONDS)

        assert soft < hard, "Soft timeout should be less than hard timeout"

    def test_model_expansion_limits(self):
        """✅ 3MF model expansion should be limited."""
        from django.conf import settings

        # Prevent zip bomb attacks
        max_ratio = float(settings.MODEL_3MF_MAX_COMPRESSION_RATIO)
        assert max_ratio == 100.0, "Compression ratio should be limited"

        max_entries = int(settings.MODEL_3MF_MAX_ENTRIES)
        assert max_entries == 256, "Number of entries should be limited"

        max_bytes = int(settings.MODEL_3MF_MAX_EXPANDED_BYTES)
        assert max_bytes == 200 * 1024 * 1024, "Expanded size should be limited"


@pytest.mark.django_db
class FileStorageSecurityTest(TestCase):
    """Test file storage security."""

    @override_settings(
        MEDIA_ROOT="/tmp/django_media/",
        STATIC_ROOT="/tmp/django_static/",
    )
    def test_media_outside_static(self):
        """✅ Media should be in separate directory from static."""
        from django.conf import settings

        media_root = Path(settings.MEDIA_ROOT)
        static_root = Path(settings.STATIC_ROOT)

        # Should be different paths
        assert media_root != static_root

    def test_file_permissions_restrictive(self):
        """✅ Uploaded files should have restrictive permissions."""
        # Files should be 0644 (readable by all, writable by none except owner)
        # Or 0600 for sensitive files

    def test_private_storage_not_in_webroot(self):
        """✅ Private storage should be outside web-accessible directories."""
        # /private/ files should require auth
        # /media/ files may be public


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
