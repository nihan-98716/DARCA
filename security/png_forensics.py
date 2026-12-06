"""
DARC-X PNG Forensic Examination Module
Resolves Limitation 2:
Validates PNG chunks without forcing lossy JPEG recompression:
- Parses all PNG chunk headers (IHDR, PLTE, IDAT, IEND, tEXt, zTXt, iTXt, etc.)
- Validates CRC-32 checksums against zlib.crc32(chunk_type + chunk_data)
- Inspects alpha channel boundary gradient continuity for hard-edged composite splicing
- Extracts ancillary metadata strings (tEXt / zTXt / iTXt)
"""
import io
import struct
import zlib
from typing import Dict, Any, List
import numpy as np
from PIL import Image


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def analyze_png(file_bytes: bytes) -> Dict[str, Any]:
    """Performs format-native PNG forensic inspection without JPEG recompression."""
    if not file_bytes.startswith(PNG_SIGNATURE):
        return {
            "format": "PNG",
            "valid_signature": False,
            "error": "Invalid PNG magic signature",
            "tamper_indicators": ["INVALID_PNG_SIGNATURE"],
        }

    offset = 8
    chunks: List[Dict[str, Any]] = []
    crc_failures: List[Dict[str, Any]] = []
    ancillary_texts: List[Dict[str, str]] = []
    has_iend = False
    trailing_bytes = 0

    while offset + 8 <= len(file_bytes):
        length = struct.unpack(">I", file_bytes[offset:offset + 4])[0]
        chunk_type_bytes = file_bytes[offset + 4:offset + 8]
        chunk_type = chunk_type_bytes.decode("latin-1", errors="replace")

        data_start = offset + 8
        data_end = data_start + length
        crc_end = data_end + 4

        if crc_end > len(file_bytes):
            crc_failures.append({
                "chunk_type": chunk_type,
                "offset": offset,
                "reason": "Truncated chunk before CRC-32",
            })
            break

        chunk_data = file_bytes[data_start:data_end]
        recorded_crc = struct.unpack(">I", file_bytes[data_end:crc_end])[0]
        computed_crc = zlib.crc32(chunk_type_bytes + chunk_data) & 0xFFFFFFFF
        crc_valid = (recorded_crc == computed_crc)

        if not crc_valid:
            crc_failures.append({
                "chunk_type": chunk_type,
                "offset": offset,
                "recorded_crc": hex(recorded_crc),
                "computed_crc": hex(computed_crc),
            })

        # Extract ancillary text metadata
        if chunk_type == "tEXt":
            parts = chunk_data.split(b"\x00", 1)
            key = parts[0].decode("latin-1", errors="replace")
            val = parts[1].decode("latin-1", errors="replace") if len(parts) > 1 else ""
            ancillary_texts.append({"chunk": "tEXt", "key": key, "value": val[:300]})
        elif chunk_type == "zTXt":
            parts = chunk_data.split(b"\x00", 1)
            key = parts[0].decode("latin-1", errors="replace")
            val = ""
            if len(parts) > 1 and len(parts[1]) > 1:
                try:
                    val = zlib.decompress(parts[1][1:]).decode("latin-1", errors="replace")
                except Exception:
                    val = "<compressed-unreadable>"
            ancillary_texts.append({"chunk": "zTXt", "key": key, "value": val[:300]})
        elif chunk_type == "iTXt":
            parts = chunk_data.split(b"\x00", 1)
            key = parts[0].decode("utf-8", errors="replace")
            ancillary_texts.append({"chunk": "iTXt", "key": key, "value": "<international-text>"})

        chunks.append({
            "type": chunk_type,
            "length": length,
            "offset": offset,
            "crc_valid": crc_valid,
        })

        offset = crc_end
        if chunk_type == "IEND":
            has_iend = True
            trailing_bytes = len(file_bytes) - offset
            break

    # Alpha-channel boundary continuity analysis
    alpha_analysis = {
        "has_alpha": False,
        "hard_edge_ratio": 0.0,
        "boundary_anomaly_detected": False,
    }
    try:
        img = Image.open(io.BytesIO(file_bytes))
        if "A" in img.getbands():
            alpha_analysis["has_alpha"] = True
            alpha = np.array(img.getchannel("A"), dtype=np.float32)
            # Measure sharp 0->255 transitions along semi-transparent / opaque edges
            dx = np.abs(np.diff(alpha, axis=1))
            dy = np.abs(np.diff(alpha, axis=0))
            edge_pixels = int(np.sum(dx > 200)) + int(np.sum(dy > 200))
            total_edges = int(np.sum(dx > 10)) + int(np.sum(dy > 10))
            hard_ratio = float(edge_pixels / max(total_edges, 1))
            alpha_analysis["hard_edge_ratio"] = round(hard_ratio, 4)
            alpha_analysis["boundary_anomaly_detected"] = (total_edges > 50 and hard_ratio > 0.75)
    except Exception:
        pass

    tamper_indicators = []
    if crc_failures:
        tamper_indicators.append("PNG_CHUNK_CRC_MISMATCH")
    if not has_iend:
        tamper_indicators.append("PNG_MISSING_IEND_CHUNK")
    if trailing_bytes > 0:
        tamper_indicators.append("PNG_TRAILING_DATA_AFTER_IEND")
    if alpha_analysis["boundary_anomaly_detected"]:
        tamper_indicators.append("PNG_ALPHA_HARD_EDGE_COMPOSITE")

    return {
        "format": "PNG",
        "valid_signature": True,
        "jpeg_ela_bypassed": True,
        "chunk_count": len(chunks),
        "chunks": chunks[:50],
        "crc_valid_all": len(crc_failures) == 0,
        "crc_failures": crc_failures,
        "has_iend": has_iend,
        "trailing_bytes_after_iend": trailing_bytes,
        "ancillary_metadata": ancillary_texts,
        "alpha_analysis": alpha_analysis,
        "tamper_indicators": tamper_indicators,
        "summary": (
            f"PNG structural audit: {len(chunks)} chunks inspected, "
            f"{len(crc_failures)} CRC-32 failure(s), trailing={trailing_bytes}B. "
            "JPEG ELA bypassed to prevent lossy quantization contamination."
        ),
    }
