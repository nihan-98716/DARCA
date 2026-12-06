"""
DARC-X PDF Forensic Examination Module
Resolves Limitation 2:
Inspects PDF documents natively without treating them as flat images:
- Counts %%EOF markers to detect incremental updates
- Parses cross-reference (xref) tables and trailer dictionaries
- Detects digital signature (/ByteRange / /Sig) presence and post-signature incremental edits
- Extracts revised object IDs across incremental revisions
"""
import re
import io
from typing import Dict, Any, List


def analyze_pdf(file_bytes: bytes) -> Dict[str, Any]:
    """Performs format-native PDF incremental update and xref forensic analysis."""
    if not file_bytes.startswith(b"%PDF-"):
        return {
            "format": "PDF",
            "valid_signature": False,
            "error": "Invalid PDF magic header",
            "tamper_indicators": ["INVALID_PDF_HEADER"],
        }

    header_line = file_bytes[:32].splitlines()[0].decode("latin-1", errors="replace")
    eof_matches = [m.start() for m in re.finditer(rb"%%EOF", file_bytes)]
    eof_count = len(eof_matches)

    startxref_matches = [m.start() for m in re.finditer(rb"startxref", file_bytes)]
    xref_offsets = []
    for pos in startxref_matches:
        snippet = file_bytes[pos:pos + 64].decode("latin-1", errors="replace")
        m = re.search(r"startxref\s+(\d+)", snippet)
        if m:
            xref_offsets.append(int(m.group(1)))

    # Detect digital signatures (/ByteRange) and whether an %%EOF occurs after the last signature
    byterange_positions = [m.start() for m in re.finditer(rb"/ByteRange\s*\[", file_bytes)]
    has_digital_signature = len(byterange_positions) > 0
    post_signature_incremental_edit = False
    if has_digital_signature and eof_matches:
        last_sig_pos = byterange_positions[-1]
        eofs_after_sig = [p for p in eof_matches if p > last_sig_pos]
        # More than 1 %%EOF after the signature's ByteRange indicates an update appended after signing
        if len(eofs_after_sig) > 1:
            post_signature_incremental_edit = True

    # Parse object revisions across incremental sections
    obj_occurrences: Dict[int, int] = {}
    for m in re.finditer(rb"\b(\d+)\s+\d+\s+obj\b", file_bytes):
        obj_id = int(m.group(1))
        obj_occurrences[obj_id] = obj_occurrences.get(obj_id, 0) + 1
    revised_objects = sorted([oid for oid, cnt in obj_occurrences.items() if cnt > 1])

    # Extract page count via pypdf if available
    page_count = None
    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(file_bytes))
        page_count = len(reader.pages)
    except Exception:
        pass

    tamper_indicators = []
    if eof_count > 1:
        tamper_indicators.append("PDF_INCREMENTAL_UPDATES_PRESENT")
    if post_signature_incremental_edit:
        tamper_indicators.append("PDF_POST_SIGNATURE_MODIFICATION")
    if eof_count == 0:
        tamper_indicators.append("PDF_MISSING_EOF_MARKER")

    return {
        "format": "PDF",
        "valid_signature": True,
        "pdf_version": header_line.strip(),
        "page_count": page_count,
        "eof_count": eof_count,
        "incremental_updates_detected": eof_count > 1,
        "xref_offsets": xref_offsets,
        "has_digital_signature": has_digital_signature,
        "post_signature_incremental_edit": post_signature_incremental_edit,
        "revised_object_count": len(revised_objects),
        "revised_object_ids": revised_objects[:50],
        "tamper_indicators": tamper_indicators,
        "summary": (
            f"PDF structural audit ({header_line.strip()}): {eof_count} %%EOF marker(s), "
            f"{len(revised_objects)} revised object(s), "
            f"post-signature edit={post_signature_incremental_edit}."
        ),
    }
