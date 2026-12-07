"""
DARC-X Format-Aware Forensic Dispatcher
Resolves Limitation 2:
Inspects magic bytes / headers and routes each evidence asset to its
format-native forensic examination module (JPEG, PNG, PDF, or Generic Binary).
"""
import hashlib
import math
from typing import Dict, Any, Optional

from png_forensics import analyze_png
from pdf_forensics import analyze_pdf


def detect_format(file_bytes: bytes, filename: str = "") -> str:
    """Detects true file format via magic bytes first, falling back to extension."""
    if file_bytes.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if file_bytes.startswith(b"%PDF-"):
        return "PDF"
    if file_bytes.startswith(b"RIFF") and b"WEBP" in file_bytes[:16]:
        return "WEBP"
    if file_bytes.startswith(b"II*\x00") or file_bytes.startswith(b"MM\x00*"):
        return "TIFF"
    if file_bytes.startswith(b"BM"):
        return "BMP"
    if file_bytes.startswith(b"GIF8"):
        return "GIF"

    ext = filename.lower().rsplit(".", 1)[-1] if "." in (filename or "") else ""
    if ext in ("jpg", "jpeg"):
        return "JPEG"
    if ext == "png":
        return "PNG"
    if ext == "pdf":
        return "PDF"
    if ext in ("mp4", "mov", "m4v"):
        return "MP4"
    if ext in ("wav", "wave"):
        return "WAV"
    if ext == "mp3":
        return "MP3"
    return "GENERIC"


def _analyze_media_container(file_bytes: bytes, filename: str, fmt: str) -> Dict[str, Any]:
    """Audits audio/video container headers (MP4/MOV atoms, WAV RIFF chunks) + Merkle segments."""
    import struct
    from document_forensics import compute_document_merkle_tree

    atoms = []
    if fmt == "MP4" or (len(file_bytes) >= 8 and file_bytes[4:8] == b"ftyp"):
        offset = 0
        while offset + 8 <= len(file_bytes) and len(atoms) < 32:
            size = struct.unpack(">I", file_bytes[offset:offset + 4])[0]
            atom_type = file_bytes[offset + 4:offset + 8].decode("latin-1", errors="replace")
            atoms.append({"type": atom_type, "size": size, "offset": offset})
            if size < 8:
                break
            offset += size
    elif fmt == "WAV" or (file_bytes.startswith(b"RIFF") and b"WAVE" in file_bytes[8:16]):
        offset = 12
        while offset + 8 <= len(file_bytes) and len(atoms) < 32:
            chunk_id = file_bytes[offset:offset + 4].decode("latin-1", errors="replace")
            chunk_sz = struct.unpack("<I", file_bytes[offset + 4:offset + 8])[0]
            atoms.append({"type": chunk_id, "size": chunk_sz, "offset": offset})
            offset += 8 + chunk_sz + (chunk_sz % 2)

    merkle_info = compute_document_merkle_tree(file_bytes, filename or f"media.{fmt.lower()}")
    return {
        "format": fmt,
        "dispatcher_route": "MEDIA_CONTAINER_ATOM_MERKLE",
        "sha256": hashlib.sha256(file_bytes).hexdigest(),
        "size_bytes": len(file_bytes),
        "byte_entropy_bits": _shannon_entropy(file_bytes),
        "container_atoms": atoms,
        "merkle_root": merkle_info["merkle_root"],
        "segment_count": len(merkle_info["segments"]),
        "ela_applicable": False,
        "summary": f"Media container audit ({fmt}): {len(atoms)} atom/chunk headers parsed, {len(merkle_info['segments'])} Merkle segments.",
    }


def _shannon_entropy(data: bytes) -> float:
    if not data:
        return 0.0
    counts = [0] * 256
    for b in data:
        counts[b] += 1
    n = len(data)
    entropy = 0.0
    for c in counts:
        if c:
            p = c / n
            entropy -= p * math.log2(p)
    return round(entropy, 4)


def dispatch_forensic_analysis(
    file_bytes: bytes,
    filename: str = "",
    original_bytes: Optional[bytes] = None,
    include_visual_b64: bool = False,
) -> Dict[str, Any]:
    """
    Routes `file_bytes` to the appropriate format-native forensic analyzer.
    Prevents format contamination (e.g., never forces PNG/TIFF through JPEG ELA).
    """
    fmt = detect_format(file_bytes, filename)
    sha256_hex = hashlib.sha256(file_bytes).hexdigest()

    if fmt == "JPEG":
        import base64
        from ela import compute_ela, compute_lsb_steganography
        from frequency_forensics import compute_2d_fft_spectrum, compute_block_dct_splicing

        try:
            ela_png = compute_ela(file_bytes)
            fft_res = compute_2d_fft_spectrum(file_bytes)
            dct_res = compute_block_dct_splicing(file_bytes, original_bytes=original_bytes)
            lsb_res = compute_lsb_steganography(file_bytes)

            result = {
                "format": "JPEG",
                "dispatcher_route": "JPEG_ELA_DCT_FFT_LSB",
                "sha256": sha256_hex,
                "ela_applicable": True,
                "ai_synthesis_probability": fft_res["ai_synthesis_probability"],
                "is_ai_suspect": fft_res["is_ai_suspect"],
                "fft_summary": fft_res["summary"],
                "splicing_detected": dct_res["splicing_detected"],
                "spliced_regions": dct_res["spliced_regions"],
                "anomaly_score": dct_res["anomaly_score"],
                "dct_summary": dct_res["summary"],
                "calibrated_assessment": dct_res.get("calibrated_assessment"),
                "lsb_entropy": lsb_res["lsb_entropy"],
                "stego_suspect": lsb_res["stego_suspect"],
                "lsb_summary": lsb_res["summary"],
            }
            if include_visual_b64:
                result["ela_image_data"] = "data:image/png;base64," + base64.b64encode(ela_png).decode("ascii")
                result["fft_image_data"] = "data:image/png;base64," + base64.b64encode(fft_res["fft_png_bytes"]).decode("ascii")
                result["dct_image_data"] = "data:image/png;base64," + base64.b64encode(dct_res["dct_png_bytes"]).decode("ascii")
                result["lsb_image_data"] = "data:image/png;base64," + base64.b64encode(lsb_res["lsb_png_bytes"]).decode("ascii")
            return result
        except Exception as exc:
            return {
                "format": "JPEG",
                "dispatcher_route": "JPEG_CORRUPT_FALLBACK",
                "sha256": sha256_hex,
                "ela_applicable": False,
                "error": f"Corrupt or truncated JPEG stream: {exc}",
            }
        return result

    if fmt == "PNG":
        import base64
        from ela import compute_lsb_steganography
        png_res = analyze_png(file_bytes)
        png_res["dispatcher_route"] = "PNG_CHUNK_CRC_ALPHA_LSB"
        png_res["sha256"] = sha256_hex
        png_res["ela_applicable"] = False
        try:
            lsb_res = compute_lsb_steganography(file_bytes)
            png_res["lsb_entropy"] = lsb_res["lsb_entropy"]
            png_res["stego_suspect"] = lsb_res["stego_suspect"]
            png_res["lsb_summary"] = lsb_res["summary"]
            if include_visual_b64:
                png_res["lsb_image_data"] = "data:image/png;base64," + base64.b64encode(lsb_res["lsb_png_bytes"]).decode("ascii")
        except Exception as e:
            png_res["lsb_error"] = str(e)
        return png_res

    if fmt == "PDF":
        pdf_res = analyze_pdf(file_bytes)
        pdf_res["dispatcher_route"] = "PDF_INCREMENTAL_XREF"
        pdf_res["sha256"] = sha256_hex
        pdf_res["ela_applicable"] = False
        return pdf_res

    if fmt in ("MP4", "WAV", "MP3"):
        return _analyze_media_container(file_bytes, filename, fmt)

    # Generic / Document / Binary fallback: Hierarchical Merkle + Entropy
    from document_forensics import compute_document_merkle_tree
    merkle_info = compute_document_merkle_tree(file_bytes, filename or "binary.bin")
    return {
        "format": fmt,
        "dispatcher_route": "GENERIC_MERKLE_ENTROPY",
        "sha256": sha256_hex,
        "size_bytes": len(file_bytes),
        "byte_entropy_bits": _shannon_entropy(file_bytes),
        "merkle_root": merkle_info["merkle_root"],
        "segment_count": len(merkle_info["segments"]),
        "ela_applicable": False,
        "summary": f"Generic binary forensic profile ({fmt}): {len(merkle_info['segments'])} Merkle segments, entropy={_shannon_entropy(file_bytes)} bits/byte.",
    }
