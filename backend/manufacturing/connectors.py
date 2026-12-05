from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class ConnectorActionResult:
    accepted: bool
    mode: str
    message: str


class PrinterConnector(ABC):
    """Abstract boundary for 3D printer control; manual entry is the default."""

    @abstractmethod
    def start_job(
        self, *, printer_name: str, job_number: str, started_at: datetime
    ) -> ConnectorActionResult:
        """Start or record start of a print job."""

    @abstractmethod
    def pause_job(self, *, printer_name: str, job_number: str) -> ConnectorActionResult:
        """Pause or record pause of a print job."""

    @abstractmethod
    def complete_job(
        self,
        *,
        printer_name: str,
        job_number: str,
        completed_at: datetime,
        actual_grams: Decimal,
    ) -> ConnectorActionResult:
        """Complete or record completion of a print job."""

    @abstractmethod
    def fail_job(
        self,
        *,
        printer_name: str,
        job_number: str,
        reason: str,
        wasted_grams: Decimal,
    ) -> ConnectorActionResult:
        """Record a failed print job."""


class ManualPrinterConnector(PrinterConnector):
    """Default manual-entry connector requiring no direct printer network connection."""

    def start_job(
        self, *, printer_name: str, job_number: str, started_at: datetime
    ) -> ConnectorActionResult:
        return ConnectorActionResult(
            accepted=True,
            mode="manual",
            message=f"Operator started {job_number} on {printer_name} at {started_at.isoformat()}.",
        )

    def pause_job(self, *, printer_name: str, job_number: str) -> ConnectorActionResult:
        return ConnectorActionResult(
            accepted=True,
            mode="manual",
            message=f"Operator paused {job_number} on {printer_name}.",
        )

    def complete_job(
        self,
        *,
        printer_name: str,
        job_number: str,
        completed_at: datetime,
        actual_grams: Decimal,
    ) -> ConnectorActionResult:
        return ConnectorActionResult(
            accepted=True,
            mode="manual",
            message=(
                f"Operator completed {job_number} on {printer_name} "
                f"({actual_grams}g used) at {completed_at.isoformat()}."
            ),
        )

    def fail_job(
        self,
        *,
        printer_name: str,
        job_number: str,
        reason: str,
        wasted_grams: Decimal,
    ) -> ConnectorActionResult:
        return ConnectorActionResult(
            accepted=True,
            mode="manual",
            message=f"Operator marked {job_number} failed ({reason}; {wasted_grams}g wasted).",
        )


def get_printer_connector() -> PrinterConnector:
    """Return the active PrinterConnector (ManualPrinterConnector by default)."""
    return ManualPrinterConnector()
