#!/usr/bin/env python3
"""Encrypt an uploaded file at rest, verify the round-trip, optionally extract
text to an ephemeral temp dir, and delete the plaintext.

Standing rule: every file the user uploads is stored encrypted. This is the
one-command implementation of that rule.

Usage:
    python3 secure_doc.py SOURCE [--extract] [--name LABEL] [--keep-source]

Fixed paths:
    KEY    ~/.hermes/profiles/sema/secure/.key    (created on first run, chmod 600)
    OUTDIR ~/.hermes/profiles/sema/secure/        (.enc lands here)

Run with the Hermes venv Python so PDF/DOCX libraries are present:
    ~/.hermes/hermes-agent/venv/bin/python3 secure_doc.py FILE

Order of operations: hash -> encrypt (.enc with SHA-256 header) -> verify
round-trip -> (optional) extract text to ephemeral temp dir -> delete source
plaintext. Only the .enc and .key persist.
"""
import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
import re
from pathlib import Path

KEY_PATH = Path.home() / ".hermes/profiles/sema/secure/.key"
OUTDIR = Path.home() / ".hermes/profiles/sema/secure"
ITERATIONS = 200000


def ensure_key() -> bytes:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    if KEY_PATH.exists():
        return KEY_PATH.read_bytes()
    key = os.urandom(32)
    KEY_PATH.write_bytes(key)
    os.chmod(KEY_PATH, 0o600)
    return key


def _keyfile(key: bytes) -> Path:
    """Write the key to an ephemeral file so openssl -pass file: works without
    putting a secret in a command line / environment."""
    d = Path(tempfile.mkdtemp(prefix="enc_key_"))
    os.chmod(d, 0o700)
    kf = d / "k"
    kf.write_bytes(key)
    os.chmod(kf, 0o600)
    return kf


def _clean_keyfile(kf: Path) -> None:
    try:
        kf.unlink(missing_ok=True)
        kf.parent.rmdir()
    except OSError:
        pass


def _run(cmd: list, stdin: bytes = b"") -> bytes:
    r = subprocess.run(cmd, input=stdin, capture_output=True)
    if r.returncode != 0:
        sys.stderr.write("CMD FAILED: %s%s" % (
            " ".join(cmd), r.stderr.decode(errors="replace")))
        sys.exit(1)
    return r.stdout


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def encrypt(src: Path, enc: Path, key: bytes) -> str:
    h = sha256_bytes(src.read_bytes())
    kf = _keyfile(key)
    try:
        raw = _run(["openssl", "enc", "-e", "-aes-256-cbc", "-pbkdf2",
                    "-iter", str(ITERATIONS), "-pass", "file:" + str(kf),
                    "-in", str(src)])
    finally:
        _clean_keyfile(kf)
    enc.write_bytes(("SHA-256:" + h + "\n").encode() + raw)
    return h


def decrypt_body(body: bytes, key: bytes):
    # macOS LibreSSL fails on `-in -` (stdin) for enc/dec; always use a file.
    kf = _keyfile(key)
    bd = Path(tempfile.mkdtemp(prefix="enc_body_"))
    os.chmod(bd, 0o700)
    bf = bd / "b"
    bf.write_bytes(body)
    out = bd / "out"
    try:
        _run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2",
              "-iter", str(ITERATIONS), "-pass", "file:" + str(kf),
              "-in", str(bf), "-out", str(out)])
        return out.read_bytes()
    finally:
        _clean_keyfile(kf)
        shutil.rmtree(bd, ignore_errors=True)


def verify(enc: Path, key: bytes) -> None:
    blob = enc.read_bytes()
    head, sep, body = blob.partition(b"\n")
    if not sep or not head.startswith(b"SHA-256:"):
        sys.stderr.write("corrupt .enc: missing SHA-256 header\n")
        sys.exit(1)
    header_hash = head.decode().split(":", 1)[1].strip()
    got = sha256_bytes(decrypt_body(body, key))
    if got != header_hash:
        sys.stderr.write("round-trip hash mismatch: %s != %s\n" % (got, header_hash))
        sys.exit(1)
    print("round-trip OK (sha256=%s)" % header_hash)


def _extract_pdf(src: Path, tmp: Path, py: Path) -> None:
    # pypdf in the venv first, pdftotext (poppler) as fallback. Use chr(10)
    # for the newline so the inner one-liner carries no backslash escapes.
    r = subprocess.run([str(py), "-c",
        "import sys, pypdf as p;"
        "r=p.PdfReader(sys.argv[1]);"
        "open(sys.argv[2],'w').write(chr(10).join((pg.extract_text() or '') for pg in r.pages))",
        str(src), str(tmp)], capture_output=True, text=True)
    if r.returncode == 0:
        return
    r2 = subprocess.run(["pdftotext", str(src), str(tmp)], capture_output=True, text=True)
    if r2.returncode != 0:
        sys.stderr.write("PDF extraction failed: " + (r.stderr + "\n" + r2.stderr).strip())
        sys.exit(1)


def _extract_docx(src: Path, tmp: Path, py: Path) -> None:
    r = subprocess.run([str(py), "-c",
        "import sys, zipfile, re;"
        "z=zipfile.ZipFile(sys.argv[1]);"
        "x=z.read('word/document.xml').decode('utf-8');"
        "x=re.sub(r'</w:p>', chr(10), x);"
        "x=re.sub('<[^>]+>', '', x);"
        "open(sys.argv[2],'w').write(x)",
        str(src), str(tmp)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.stderr.write("DOCX extraction failed: " + r.stderr.strip())
        sys.exit(1)


def extract_text(src: Path, outdir: Path) -> Path:
    tmp = outdir / (src.stem + ".txt")
    venv = Path.home() / ".hermes/hermes-agent/venv/bin/python3"
    py = venv if venv.exists() else Path(sys.executable)
    ext = src.suffix.lower()
    if ext == ".pdf":
        _extract_pdf(src, tmp, py)
    elif ext == ".docx":
        _extract_docx(src, tmp, py)
    else:
        shutil.copy2(src, tmp)
    return tmp


def main():
    ap = argparse.ArgumentParser(description="Encrypt an uploaded file at rest and verify it.")
    ap.add_argument("source")
    ap.add_argument("--extract", action="store_true", help="also extract text to an ephemeral temp dir")
    ap.add_argument("--name", help="label for the .enc file (default: source stem)")
    ap.add_argument("--keep-source", action="store_true", help="do not delete the source plaintext")
    a = ap.parse_args()

    src = Path(a.source).expanduser().resolve()
    if not src.exists():
        sys.stderr.write("not found: %s\n" % src)
        sys.exit(1)

    key = ensure_key()
    enc = OUTDIR / ("%s%s.enc" % (a.name or src.stem, src.suffix))
    h = encrypt(src, enc, key)
    verify(enc, key)
    print("encrypted: %s (sha256=%s)" % (enc, h))

    # Extract BEFORE deleting the source (extract and source are byte-identical).
    if a.extract:
        tmpdir = Path(tempfile.mkdtemp(prefix="enc_extract_"))
        os.chmod(tmpdir, 0o700)
        out = extract_text(src, tmpdir)
        print("text: %s (%d bytes)" % (out, out.stat().st_size))
        shutil.rmtree(tmpdir, ignore_errors=True)

    if a.keep_source:
        print("kept source (debug): %s" % src)
    else:
        src.unlink()
        print("deleted source: %s" % src)


if __name__ == "__main__":
    main()
