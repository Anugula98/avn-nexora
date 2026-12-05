from __future__ import annotations

import io
import zipfile
from pathlib import PurePosixPath
from typing import Any

import numpy as np
import trimesh
from django.conf import settings

from printing.models import PrinterProfile


class MeshAnalysisError(ValueError):
    """Raised when a model cannot be parsed or violates safety limits."""


def check_3mf_zip_safety(payload: bytes) -> None:
    """Protect against 3MF zip bombs by capping entries, expanded size, and ratio."""
    max_entries = int(getattr(settings, "MODEL_3MF_MAX_ENTRIES", 256))
    max_expanded = int(getattr(settings, "MODEL_3MF_MAX_EXPANDED_BYTES", 200 * 1024 * 1024))
    max_ratio = float(getattr(settings, "MODEL_3MF_MAX_COMPRESSION_RATIO", 100.0))

    try:
        with zipfile.ZipFile(io.BytesIO(payload), "r") as zf:
            infos = zf.infolist()
            if len(infos) > max_entries:
                raise MeshAnalysisError(f"3MF archive exceeds maximum entry count ({max_entries}).")

            total_expanded = 0
            compressed_base = max(len(payload), 1)
            for info in infos:
                posix = PurePosixPath(info.filename)
                if posix.is_absolute() or ".." in posix.parts:
                    raise MeshAnalysisError("3MF archive contains unsafe path traversal.")

                total_expanded += int(info.file_size)
                if total_expanded > max_expanded:
                    raise MeshAnalysisError("3MF archive exceeds maximum expanded size limit.")

                if info.compress_size > 0:
                    entry_ratio = info.file_size / info.compress_size
                    if entry_ratio > max_ratio:
                        raise MeshAnalysisError(
                            "3MF archive rejected due to excessive compression ratio."
                        )

            if (total_expanded / compressed_base) > max_ratio:
                raise MeshAnalysisError(
                    "3MF archive rejected due to excessive total compression ratio."
                )
    except zipfile.BadZipFile as exc:
        raise MeshAnalysisError("Corrupted 3MF archive.") from exc


def _count_non_manifold_edges(mesh: trimesh.Trimesh) -> int:
    edges = mesh.edges_sorted
    if len(edges) == 0:
        return 0
    _, counts = np.unique(edges, axis=0, return_counts=True)
    return int(np.sum(counts != 2))


def _load_trimesh(payload: bytes, file_format: str) -> trimesh.Trimesh:
    try:
        loaded = trimesh.load(
            io.BytesIO(payload),
            file_type=file_format,
            force="mesh",
        )
    except Exception as exc:
        raise MeshAnalysisError(f"Could not parse {file_format.upper()} mesh: {exc}") from exc

    if isinstance(loaded, trimesh.Scene):
        geometries = [g for g in loaded.geometry.values() if isinstance(g, trimesh.Trimesh)]
        if not geometries:
            raise MeshAnalysisError("Model contains no triangle mesh geometry.")
        mesh = trimesh.util.concatenate(geometries)
    elif isinstance(loaded, trimesh.Trimesh):
        mesh = loaded
    else:
        raise MeshAnalysisError("Unsupported geometry type in model file.")

    if len(mesh.faces) == 0 or len(mesh.vertices) == 0:
        raise MeshAnalysisError("Model mesh has zero triangles or vertices.")

    return mesh


def fits_printer(dims: tuple[float, float, float], printer: PrinterProfile) -> bool:
    if (
        printer.build_volume_x_mm <= 0
        or printer.build_volume_y_mm <= 0
        or printer.build_volume_z_mm <= 0
    ):
        return False
    x, y, z = dims
    px, py, pz = (
        float(printer.build_volume_x_mm),
        float(printer.build_volume_y_mm),
        float(printer.build_volume_z_mm),
    )
    return (x <= px and y <= py and z <= pz) or (y <= px and x <= py and z <= pz)


def analyze_mesh_payload(
    *,
    payload: bytes,
    file_format: str,
    printers: list[PrinterProfile] | None = None,
) -> dict[str, Any]:
    """Analyze a validated STL/3MF/OBJ payload and return structured metrics + warnings."""
    if file_format == "3mf":
        check_3mf_zip_safety(payload)

    mesh = _load_trimesh(payload, file_format)
    initial_watertight = bool(mesh.is_watertight)
    initial_non_manifold = _count_non_manifold_edges(mesh)

    repair_applied = False
    if not initial_watertight or initial_non_manifold > 0:
        repaired = mesh.copy()
        try:
            trimesh.repair.fix_normals(repaired)
            trimesh.repair.fill_holes(repaired)
            repaired_non_manifold = _count_non_manifold_edges(repaired)
            if (repaired.is_watertight and not initial_watertight) or (
                repaired_non_manifold < initial_non_manifold
            ):
                mesh = repaired
                repair_applied = True
        except Exception:
            repair_applied = False

    extents = mesh.extents
    dim_x = round(float(extents[0]), 4)
    dim_y = round(float(extents[1]), 4)
    dim_z = round(float(extents[2]), 4)

    volume_mm3 = round(abs(float(mesh.volume)), 4)
    surface_area_mm2 = round(float(mesh.area), 4)
    triangle_count = int(len(mesh.faces))
    is_watertight = bool(mesh.is_watertight)
    non_manifold_edges = _count_non_manifold_edges(mesh)

    if printers is None:
        printers = list(PrinterProfile.objects.filter(is_active=True).order_by("name"))

    configured_printers = [
        p
        for p in printers
        if p.build_volume_x_mm > 0 and p.build_volume_y_mm > 0 and p.build_volume_z_mm > 0
    ]
    compatible_printers = [
        {"id": p.pk, "name": p.name}
        for p in configured_printers
        if fits_printer((dim_x, dim_y, dim_z), p)
    ]

    warnings: list[str] = []
    if not is_watertight:
        warnings.append("Mesh is not watertight; printability may require manual review.")
    if non_manifold_edges > 0:
        warnings.append(f"Mesh has {non_manifold_edges} non-manifold edges.")

    fits_any_printer = True
    if configured_printers and not compatible_printers:
        fits_any_printer = False
        warnings.append("Model exceeds the build volume of all registered printers.")

    return {
        "bounding_box_mm": {"x": dim_x, "y": dim_y, "z": dim_z},
        "volume_mm3": volume_mm3,
        "volume_cm3": round(volume_mm3 / 1000.0, 4),
        "surface_area_mm2": surface_area_mm2,
        "triangle_count": triangle_count,
        "is_watertight": is_watertight,
        "non_manifold_edges": non_manifold_edges,
        "repair_applied": repair_applied,
        "compatible_printers": compatible_printers,
        "fits_any_printer": fits_any_printer,
        "warnings": warnings,
    }
