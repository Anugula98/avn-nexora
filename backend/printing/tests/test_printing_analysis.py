from __future__ import annotations

import io
import math
import socket
import threading
import zipfile
from unittest.mock import patch

import numpy as np
import pytest
import trimesh
from celery.exceptions import SoftTimeLimitExceeded
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import override_settings
from rest_framework.test import APIClient

from accounts.rbac import ROLE_CUSTOMER, ROLE_QUOTATION_MANAGER, ensure_rbac_groups
from audit.models import AuditLog
from printing.models import ModelFile, PrinterProfile
from printing.scanner import EICAR_SIGNATURE
from printing.storage import save_local_object
from printing.tasks import analyze_model_file

User = get_user_model()


def _export_stl_bytes(mesh: trimesh.Trimesh) -> bytes:
    data = mesh.export(file_type="stl")
    assert isinstance(data, bytes)
    return data


def _export_obj_bytes(mesh: trimesh.Trimesh) -> bytes:
    text = mesh.export(file_type="obj")
    assert isinstance(text, str)
    return text.encode("utf-8")


@pytest.fixture
def tmp_private_storage(tmp_path, settings):
    settings.PRIVATE_STORAGE_ROOT = tmp_path / "private_storage"
    settings.CLOUDINARY_URL = ""
    settings.CLOUDINARY_CLOUD_NAME = ""
    settings.CLOUDINARY_API_KEY = ""
    settings.CLOUDINARY_API_SECRET = ""
    return settings.PRIVATE_STORAGE_ROOT


def _create_uploaded_model(
    *,
    user,
    filename: str,
    fmt: str,
    payload: bytes,
) -> ModelFile:
    key = f"printing/models/user-{user.pk}/{filename}"
    save_local_object(key, payload)
    return ModelFile.objects.create(
        owner=user,
        original_name=filename,
        size_bytes=len(payload),
        format=fmt,
        declared_mime_type="application/octet-stream",
        storage_key=key,
        status=ModelFile.STATUS_UPLOADED,
        analysis_status=ModelFile.ANALYSIS_PENDING,
    )


@pytest.mark.django_db
def test_cube_and_cylinder_analysis_metrics(tmp_private_storage):
    user = User.objects.create_user(email="geom@example.com", password="StrongPassword123!")
    PrinterProfile.objects.create(
        name="Bambu Lab H2D",
        build_volume_x_mm=350,
        build_volume_y_mm=320,
        build_volume_z_mm=325,
        is_active=True,
    )

    cube = trimesh.creation.box(extents=[10.0, 20.0, 30.0])
    cube_mf = _create_uploaded_model(
        user=user,
        filename="cube.stl",
        fmt=ModelFile.FORMAT_STL,
        payload=_export_stl_bytes(cube),
    )
    assert analyze_model_file(str(cube_mf.id)) == ModelFile.ANALYSIS_OK
    cube_mf.refresh_from_db()
    res = cube_mf.analysis_result
    assert res["bounding_box_mm"] == {"x": 10.0, "y": 20.0, "z": 30.0}
    assert res["volume_mm3"] == pytest.approx(6000.0, rel=1e-3)
    assert res["surface_area_mm2"] == pytest.approx(2200.0, rel=1e-3)
    assert res["triangle_count"] == 12
    assert res["is_watertight"] is True
    assert res["non_manifold_edges"] == 0
    assert res["fits_any_printer"] is True
    assert [p["name"] for p in res["compatible_printers"]] == ["Bambu Lab H2D"]

    cyl = trimesh.creation.cylinder(radius=5.0, height=20.0, sections=64)
    cyl_mf = _create_uploaded_model(
        user=user,
        filename="cyl.obj",
        fmt=ModelFile.FORMAT_OBJ,
        payload=_export_obj_bytes(cyl),
    )
    assert analyze_model_file(str(cyl_mf.id)) == ModelFile.ANALYSIS_OK
    cyl_mf.refresh_from_db()
    cyl_res = cyl_mf.analysis_result
    expected_vol = math.pi * (5.0**2) * 20.0
    assert cyl_res["volume_mm3"] == pytest.approx(expected_vol, rel=0.02)
    assert cyl_res["bounding_box_mm"]["z"] == pytest.approx(20.0, rel=1e-2)
    assert cyl_res["is_watertight"] is True


@pytest.mark.django_db
def test_zip_bomb_corrupted_and_non_manifold_handled_safely(tmp_private_storage):
    user = User.objects.create_user(email="edge@example.com", password="StrongPassword123!")

    # 1. 3MF zip bomb (high compression ratio / expanded size)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("3D/3dmodel.model", b"A" * (512 * 1024))
    bomb_mf = _create_uploaded_model(
        user=user,
        filename="bomb.3mf",
        fmt=ModelFile.FORMAT_3MF,
        payload=buf.getvalue(),
    )
    with override_settings(MODEL_3MF_MAX_COMPRESSION_RATIO=5.0):
        assert analyze_model_file(str(bomb_mf.id)) == ModelFile.ANALYSIS_FAILED
    bomb_mf.refresh_from_db()
    assert bomb_mf.analysis_status == ModelFile.ANALYSIS_FAILED
    assert "compression ratio" in bomb_mf.analysis_error.lower()

    # 2. Corrupted STL mesh
    corrupt_mf = _create_uploaded_model(
        user=user,
        filename="corrupt.stl",
        fmt=ModelFile.FORMAT_STL,
        payload=b"solid broken\nnot valid vertices\n",
    )
    assert analyze_model_file(str(corrupt_mf.id)) == ModelFile.ANALYSIS_FAILED
    corrupt_mf.refresh_from_db()
    assert corrupt_mf.analysis_status == ModelFile.ANALYSIS_FAILED
    assert corrupt_mf.analysis_error

    # 3. Non-manifold / open mesh (2 triangles sharing an edge with open boundary)
    verts = np.array(
        [
            [0.0, 0.0, 0.0],
            [10.0, 0.0, 0.0],
            [0.0, 10.0, 0.0],
            [10.0, 10.0, 0.0],
            [5.0, 5.0, 10.0],
        ]
    )
    faces = np.array([[0, 1, 2], [0, 1, 3], [0, 1, 4]])
    non_manifold = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    nm_mf = _create_uploaded_model(
        user=user,
        filename="nonmanifold.obj",
        fmt=ModelFile.FORMAT_OBJ,
        payload=_export_obj_bytes(non_manifold),
    )
    assert analyze_model_file(str(nm_mf.id)) == ModelFile.ANALYSIS_WARNING
    nm_mf.refresh_from_db()
    assert nm_mf.analysis_status == ModelFile.ANALYSIS_WARNING
    assert nm_mf.analysis_result["non_manifold_edges"] > 0
    assert nm_mf.analysis_result["warnings"]


@pytest.mark.django_db
def test_eicar_and_clamd_quarantine(tmp_private_storage):
    user = User.objects.create_user(email="eicar@example.com", password="StrongPassword123!")

    # 1. Built-in EICAR test file detection
    eicar_mf = _create_uploaded_model(
        user=user,
        filename="eicar.stl",
        fmt=ModelFile.FORMAT_STL,
        payload=EICAR_SIGNATURE,
    )
    assert analyze_model_file(str(eicar_mf.id)) == ModelFile.ANALYSIS_QUARANTINED
    eicar_mf.refresh_from_db()
    assert eicar_mf.status == ModelFile.STATUS_REJECTED
    assert eicar_mf.analysis_status == ModelFile.ANALYSIS_QUARANTINED
    assert not (tmp_private_storage / eicar_mf.storage_key).exists()
    assert AuditLog.objects.filter(
        model_name="printing.ModelFile",
        action="quarantine_upload",
        object_id=str(eicar_mf.id),
    ).exists()

    # 2. Live ClamAV TCP zINSTREAM protocol check against local mock socket server
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]

    def _serve_clamd():
        conn, _ = server.accept()
        with conn:
            buf = b""
            while not buf.endswith(b"\x00\x00\x00\x00"):
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf += chunk
            conn.sendall(b"stream: Win.Test.EICAR_HDB-1 FOUND\0")

    t = threading.Thread(target=_serve_clamd, daemon=True)
    t.start()

    cube_payload = _export_stl_bytes(trimesh.creation.box(extents=[5, 5, 5]))
    clam_mf = _create_uploaded_model(
        user=user,
        filename="clam_infected.stl",
        fmt=ModelFile.FORMAT_STL,
        payload=cube_payload,
    )
    try:
        with override_settings(CLAMAV_ENABLED=True, CLAMAV_HOST="127.0.0.1", CLAMAV_PORT=port):
            assert analyze_model_file(str(clam_mf.id)) == ModelFile.ANALYSIS_QUARANTINED
    finally:
        server.close()

    clam_mf.refresh_from_db()
    assert clam_mf.status == ModelFile.STATUS_REJECTED
    assert clam_mf.analysis_status == ModelFile.ANALYSIS_QUARANTINED


@pytest.mark.django_db
def test_time_limit_and_memory_limit_failures_reported(tmp_private_storage):
    user = User.objects.create_user(email="limits@example.com", password="StrongPassword123!")
    cube_payload = _export_stl_bytes(trimesh.creation.box(extents=[5, 5, 5]))

    t_mf = _create_uploaded_model(
        user=user,
        filename="timeout.stl",
        fmt=ModelFile.FORMAT_STL,
        payload=cube_payload,
    )
    with patch("printing.tasks.run_model_analysis", side_effect=SoftTimeLimitExceeded()):
        assert analyze_model_file(str(t_mf.id)) == "failed"
    t_mf.refresh_from_db()
    assert t_mf.analysis_status == ModelFile.ANALYSIS_FAILED
    assert "time limit" in t_mf.analysis_error.lower()

    m_mf = _create_uploaded_model(
        user=user,
        filename="oom.stl",
        fmt=ModelFile.FORMAT_STL,
        payload=cube_payload,
    )
    with patch("printing.tasks.run_model_analysis", side_effect=MemoryError()):
        assert analyze_model_file(str(m_mf.id)) == "failed"
    m_mf.refresh_from_db()
    assert m_mf.analysis_status == ModelFile.ANALYSIS_FAILED
    assert "memory limit" in m_mf.analysis_error.lower()


@pytest.mark.django_db
def test_oversized_build_volume_flagged_and_printer_admin_rbac(tmp_private_storage):
    ensure_rbac_groups()
    customer = User.objects.create_user(email="cust3b@example.com", password="StrongPassword123!")
    customer.groups.add(Group.objects.get(name=ROLE_CUSTOMER))
    qm = User.objects.create_user(email="qm3b@example.com", password="StrongPassword123!")
    qm.groups.add(Group.objects.get(name=ROLE_QUOTATION_MANAGER))

    cust_client = APIClient()
    cust_client.force_authenticate(user=customer)
    assert cust_client.get("/api/v1/printing/admin/printers/").status_code == 403

    qm_client = APIClient()
    qm_client.force_authenticate(user=qm)
    create_res = qm_client.post(
        "/api/v1/printing/admin/printers/",
        {
            "name": "Bambu Lab H2D",
            "build_volume_x_mm": 350,
            "build_volume_y_mm": 320,
            "build_volume_z_mm": 325,
            "is_active": True,
        },
        format="json",
    )
    assert create_res.status_code == 201

    big_box = trimesh.creation.box(extents=[500.0, 400.0, 400.0])
    big_mf = _create_uploaded_model(
        user=customer,
        filename="too_big.stl",
        fmt=ModelFile.FORMAT_STL,
        payload=_export_stl_bytes(big_box),
    )
    assert analyze_model_file(str(big_mf.id)) == ModelFile.ANALYSIS_WARNING
    big_mf.refresh_from_db()
    assert big_mf.analysis_status == ModelFile.ANALYSIS_WARNING
    assert big_mf.analysis_result["fits_any_printer"] is False
    assert big_mf.analysis_result["compatible_printers"] == []
    assert any("exceeds the build volume" in w for w in big_mf.analysis_result["warnings"])
