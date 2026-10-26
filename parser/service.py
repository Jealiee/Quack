from __future__ import annotations

import json
import base64
import os
import re
import sys
import subprocess
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable

MAX_INPUT_BYTES = 25 * 1024 * 1024
SUPPORTED_DOCUMENT_FORMATS = {"hl7", "hl7v2", "dicom", "json", "doc", "docx", "pdf"}


@dataclass
class Field:
    field: str
    originalValue: str | None
    normalizedValue: str | None
    confidence: str
    source: str


def field_value(name: str, value: str | None, source: str, confidence: str = "high") -> Field:
    cleaned = value.strip() if value and value.strip() else None
    return Field(
        field=name,
        originalValue=cleaned,
        normalizedValue=cleaned,
        confidence=confidence if cleaned else "unknown",
        source=source,
    )


def split_repeated(value: str | None) -> list[str]:
    return [part for part in (value or "").split("~") if part.strip()]


def component(value: str | None, index: int = 0) -> str | None:
    if not value:
        return None
    parts = value.split("^")
    return parts[index].strip() if index < len(parts) and parts[index].strip() else None


def quantity(amount: str | None, units: str | None) -> str | None:
    amount_value = amount.strip() if amount and amount.strip() else None
    unit_value = component(units) or (units.strip() if units and units.strip() else None)
    if amount_value and unit_value:
        return f"{amount_value} {unit_value}"
    return amount_value or unit_value


def segment_field(segment: list[str], number: int) -> str | None:
    return segment[number] if number < len(segment) else None


def medication_fields() -> list[Field]:
    return [
        field_value("drug", None, "not found"),
        field_value("dose", None, "not found"),
        field_value("route", None, "not found"),
        field_value("frequency", None, "not found"),
        field_value("duration", None, "not found"),
        field_value("start", None, "not found"),
        field_value("end", None, "not found"),
    ]


def blank_result(source_format: str, source_name: str, warning: str, status: str = "failed") -> dict[str, Any]:
    return {
        "sourceFormat": source_format,
        "sourceName": source_name,
        "fields": [asdict(field) for field in medication_fields()],
        "warnings": [warning],
        "status": status,
    }


def extract_json_values(value: Any, path: str, fields: list[Field]) -> None:
    """Map only explicit, common medication keys; never infer from arbitrary text."""
    aliases = {
        "drug": {"drug", "medication", "medicationname", "name"},
        "dose": {"dose", "dosage", "strength", "concentration"},
        "route": {"route", "administrationroute"},
        "frequency": {"frequency", "schedule", "timing"},
        "duration": {"duration", "courseduration"},
        "start": {"start", "startdate"},
        "end": {"end", "enddate", "stopdate"},
    }
    if isinstance(value, dict):
        for key, child in value.items():
            normalized_key = re.sub(r"[^a-z0-9]", "", str(key).lower())
            child_path = f"{path}.{key}" if path else str(key)
            if isinstance(child, (str, int, float)):
                for field, names in aliases.items():
                    if normalized_key in names:
                        replace_field(fields, field, str(child), f"JSON {child_path}", "medium")
                        break
            extract_json_values(child, child_path, fields)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            extract_json_values(child, f"{path}[{index}]", fields)


def parse_json_document(content: str, source_name: str) -> dict[str, Any]:
    try:
        value = json.loads(content)
    except json.JSONDecodeError as error:
        return blank_result("json", source_name, f"Invalid JSON: {error.msg}.")
    fields = medication_fields()
    extract_json_values(value, "$", fields)
    warnings = ["JSON values were mapped only from explicit medication field names. Review every value before scheduling."]
    if not any(field.normalizedValue for field in fields):
        warnings.insert(0, "No recognized medication fields were found in this JSON document.")
    return {"sourceFormat": "json", "sourceName": source_name, "fields": [asdict(field) for field in fields], "warnings": warnings, "status": "needs_review"}


def parse_labeled_text(text: str, source_name: str, source_format: str, source: str) -> dict[str, Any]:
    if not text.strip():
        return blank_result(source_format, source_name, "The document contains no searchable text.")
    fields = medication_fields()
    extract_explicit_labels(text, source, fields)
    warnings = ["Only explicitly labelled medication values were extracted. Review the source document before scheduling."]
    if not any(field.normalizedValue for field in fields):
        warnings.insert(0, "No explicitly labelled medication information was found.")
    return {"sourceFormat": source_format, "sourceName": source_name, "fields": [asdict(field) for field in fields], "warnings": warnings, "status": "needs_review"}


def parse_docx(content: bytes, source_name: str) -> dict[str, Any]:
    try:
        import io
        from docx import Document  # type: ignore
        document = Document(io.BytesIO(content))
        pieces = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
        for table_index, table in enumerate(document.tables, start=1):
            for row_index, row in enumerate(table.rows, start=1):
                pieces.append("; ".join(cell.text.strip() for cell in row.cells if cell.text.strip()))
        return parse_labeled_text("\n".join(pieces), source_name, "docx", "DOCX text/table")
    except Exception as error:
        return blank_result("docx", source_name, f"DOCX could not be read safely: {error}")


def parse_pdf(content: bytes, source_name: str) -> dict[str, Any]:
    try:
        import io
        from pypdf import PdfReader  # type: ignore
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted:
            return blank_result("pdf", source_name, "The PDF is password-protected and cannot be processed.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
        result = parse_labeled_text(text, source_name, "pdf", "PDF text")
        if not text.strip():
            result["warnings"].insert(0, "This appears to be scanned or image-only. Local OCR is not available; use a searchable PDF.")
        return result
    except Exception as error:
        return blank_result("pdf", source_name, f"PDF could not be read safely: {error}")


def parse_doc(content: bytes, source_name: str) -> dict[str, Any]:
    """Legacy DOC requires a dedicated local extractor; do not treat it as DOCX."""
    try:
        with tempfile.NamedTemporaryFile(suffix=".doc", delete=False) as source:
            source.write(content)
            source_path = source.name
        try:
            completed = subprocess.run(["antiword", source_path], capture_output=True, text=True, timeout=20, check=False)
        finally:
            os.unlink(source_path)
        if completed.returncode != 0:
            return blank_result("doc", source_name, "This legacy DOC file could not be read by the local document extractor.")
        return parse_labeled_text(completed.stdout, source_name, "doc", "DOC text")
    except FileNotFoundError:
        return blank_result("doc", source_name, "Legacy DOC support is unavailable because the local antiword extractor is not installed.")
    except subprocess.TimeoutExpired:
        return blank_result("doc", source_name, "Legacy DOC processing exceeded the safety time limit.")
    except Exception as error:
        return blank_result("doc", source_name, f"DOC could not be read safely: {error}")


def replace_field(fields: list[Field], name: str, value: str | None, source: str, confidence: str = "high") -> None:
    for index, current in enumerate(fields):
        if current.field == name and value and value.strip():
            fields[index] = field_value(name, value, source, confidence)
            return


def parse_hl7(content: str, source_name: str = "inline") -> dict[str, Any]:
    warnings: list[str] = []
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    raw_segments = [line for line in normalized.split("\n") if line.strip()]
    if not raw_segments or not raw_segments[0].startswith("MSH"):
        return {
            "sourceFormat": "hl7",
            "sourceName": source_name,
            "fields": [asdict(field) for field in medication_fields()],
            "warnings": ["Message does not begin with an MSH segment."],
            "status": "failed",
        }

    delimiter = raw_segments[0][3] if len(raw_segments[0]) > 3 else "|"
    segments: list[list[str]] = []
    for raw in raw_segments:
        parts = raw.split(delimiter)
        if parts:
            segments.append(parts)
    fields = medication_fields()
    rx_segments = [segment for segment in segments if segment[0] in {"RXO", "RXE", "RXA"}]
    route_segment = next((segment for segment in segments if segment[0] == "RXR"), None)
    timing_segment = next((segment for segment in segments if segment[0] == "TQ1"), None)
    orc_segment = next((segment for segment in segments if segment[0] == "ORC"), None)

    for segment in rx_segments:
        kind = segment[0]
        if kind == "RXO":
            drug = component(segment_field(segment, 1)) or component(segment_field(segment, 1), 1)
            # RXO-4 is dosage form, not units. Do not mistake "tablet" or
            # another form for a dose unit when RXO-3 is missing.
            dose = quantity(segment_field(segment, 2), segment_field(segment, 3))
            replace_field(fields, "drug", drug, "RXO-1", "high")
            replace_field(fields, "dose", dose, "RXO-2/RXO-3", "high")
        elif kind == "RXE":
            drug = component(segment_field(segment, 2)) or component(segment_field(segment, 2), 1)
            # RXE-5 is dosage form; the amount/unit pair is RXE-3/RXE-4.
            dose = quantity(segment_field(segment, 3), segment_field(segment, 4))
            timing = segment_field(segment, 1)
            replace_field(fields, "drug", drug, "RXE-2", "high")
            replace_field(fields, "dose", dose, "RXE-3/RXE-4", "high")
            replace_field(fields, "frequency", component(timing, 1) or timing, "RXE-1", "medium")
        elif kind == "RXA":
            drug = component(segment_field(segment, 5)) or component(segment_field(segment, 5), 1)
            dose = quantity(segment_field(segment, 6), segment_field(segment, 7))
            replace_field(fields, "drug", drug, "RXA-5", "high")
            replace_field(fields, "dose", dose, "RXA-6/RXA-7", "high")
            replace_field(fields, "start", segment_field(segment, 3), "RXA-3", "high")
            replace_field(fields, "end", segment_field(segment, 4), "RXA-4", "high")

    if route_segment:
        replace_field(fields, "route", component(segment_field(route_segment, 1)), "RXR-1", "high")

    if timing_segment:
        timing = segment_field(timing_segment, 3) or segment_field(timing_segment, 4)
        replace_field(fields, "frequency", timing, "TQ1-3/TQ1-4", "medium")
        replace_field(fields, "duration", segment_field(timing_segment, 6), "TQ1-6", "high")
        replace_field(fields, "start", segment_field(timing_segment, 7), "TQ1-7", "medium")
        replace_field(fields, "end", segment_field(timing_segment, 8), "TQ1-8", "medium")
    elif orc_segment:
        replace_field(fields, "frequency", segment_field(orc_segment, 7), "ORC-7", "medium")

    obx_notes: list[str] = []
    for segment in (segment for segment in segments if segment[0] == "OBX"):
        note = segment_field(segment, 5)
        if note:
            obx_notes.extend(split_repeated(note))
    if obx_notes:
        warnings.append("OBX text was found. It is shown as unstructured source context and was not interpreted as a dose.")

    if not any(field.normalizedValue for field in fields):
        warnings.append("No supported medication fields were found in RXO, RXE, RXA, RXR, ORC, or TQ1 segments.")
    warnings.append("Confirm every value with a qualified clinician or the original document before relying on a reminder.")
    return {
        "sourceFormat": "hl7",
        "sourceName": source_name,
        "fields": [asdict(field) for field in fields],
        "warnings": warnings,
        "notes": obx_notes,
        "status": "needs_review",
    }


def iter_dicom_strings(dataset: Any) -> Iterable[tuple[str, str]]:
    for element in dataset:
        if getattr(element, "VR", None) == "SQ":
            for item in element.value:
                yield from iter_dicom_strings(item)
        elif isinstance(getattr(element, "value", None), (str, bytes)):
            value = element.value.decode(errors="replace") if isinstance(element.value, bytes) else str(element.value)
            yield str(element.tag), value


def extract_explicit_labels(text: str, source: str, fields: list[Field]) -> None:
    labels = {
        "drug": r"(?:medication(?:\s+name)?|drug|medicine)",
        "dose": r"dose",
        "route": r"route",
        "frequency": r"(?:frequency|instructions?)",
        "duration": r"duration",
        "start": r"(?:start|begin(?:ning)?)",
        "end": r"(?:end|stop|finish(?:ing)?)",
    }
    for name, label in labels.items():
        match = re.search(rf"(?:^|[\r\n;])\s*{label}\s*[:=]\s*([^\r\n;]+)", text, re.I)
        if match:
            replace_field(fields, name, match.group(1), source, "medium")


def parse_dicom(content: bytes, source_name: str = "inline") -> dict[str, Any]:
    fields = medication_fields()
    warnings = [
        "DICOM usually does not contain a medication order. Only structured text present in the file can be reviewed.",
        "Encapsulated PDFs and free-text reports require a separate document review workflow; no dose is inferred.",
    ]
    try:
        import io
        import pydicom  # type: ignore
        dataset = pydicom.dcmread(io.BytesIO(content), force=False)
        textual_values = list(iter_dicom_strings(dataset))
        medication_text = [value for tag, value in textual_values if re.search(r"medicat|dose|route|frequency|drug", value, re.I)]
        for tag, value in textual_values:
            extract_explicit_labels(value, f"DICOM {tag}", fields)
        if medication_text:
            warnings.append("Medication-related text was found in DICOM and requires manual review; fields were not guessed from prose.")
        encapsulated = dataset.get((0x0042, 0x0011))
        if encapsulated is not None:
            warnings.append("The file contains an encapsulated document. Any extracted values still require manual review.")
            document = encapsulated.value if isinstance(encapsulated.value, bytes) else b""
            if document.startswith(b"%PDF"):
                try:
                    from pypdf import PdfReader  # type: ignore
                    pdf_text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(document)).pages)
                    extract_explicit_labels(pdf_text, "encapsulated PDF text", fields)
                except ImportError:
                    warnings.append("pypdf is not installed; the encapsulated PDF was not opened.")
                except Exception as error:
                    warnings.append(f"The encapsulated PDF could not be read safely: {error}")
        return {
            "sourceFormat": "dicom",
            "sourceName": source_name,
            "fields": [asdict(field) for field in fields],
            "warnings": warnings,
            "notes": medication_text,
            "status": "needs_review",
        }
    except ImportError:
        return {
            "sourceFormat": "dicom",
            "sourceName": source_name,
            "fields": [asdict(field) for field in fields],
            "warnings": warnings + ["pydicom is not installed; DICOM parsing is unavailable in this environment."],
            "status": "failed",
        }
    except Exception as error:  # malformed files must become reviewable errors, not crashes
        return {
            "sourceFormat": "dicom",
            "sourceName": source_name,
            "fields": [asdict(field) for field in fields],
            "warnings": warnings + [f"DICOM could not be parsed safely: {error}"],
            "status": "failed",
        }


def parse_document(content: str | bytes, document_format: str, source_name: str = "inline") -> dict[str, Any]:
    size = len(content.encode("utf-8")) if isinstance(content, str) else len(content)
    if size > MAX_INPUT_BYTES:
        raise ValueError(f"Input exceeds the {MAX_INPUT_BYTES // (1024 * 1024)} MiB safety limit.")
    normalized_format = document_format.lower()
    if normalized_format not in SUPPORTED_DOCUMENT_FORMATS:
        raise ValueError("Unsupported document format.")
    if normalized_format in {"hl7", "hl7v2"}:
        return parse_hl7(content.decode(errors="replace") if isinstance(content, bytes) else content, source_name)
    if normalized_format == "dicom":
        return parse_dicom(content.encode() if isinstance(content, str) else content, source_name)
    if normalized_format == "json":
        return parse_json_document(content.decode(errors="replace") if isinstance(content, bytes) else content, source_name)
    binary = content.encode() if isinstance(content, str) else content
    if normalized_format == "docx":
        return parse_docx(binary, source_name)
    if normalized_format == "doc":
        return parse_doc(binary, source_name)
    return parse_pdf(binary, source_name)


def main() -> int:
    request = json.load(sys.stdin)
    content: str | bytes = request.get("content", "")
    if request.get("base64"):
        content = base64.b64decode(content, validate=True)
    response = parse_document(content, request.get("format", ""), request.get("sourceName", "inline"))
    json.dump(response, sys.stdout)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        json.dump({"status": "failed", "warnings": [str(error)], "fields": []}, sys.stdout)
        raise SystemExit(1)
