"""Copy the accepted deck of one run to output/ and export it to PDF with LibreOffice. No model is used.

Usage: python scripts/export_final.py run_02
The PDF comes straight from the PPTX, with no editing in between; output/export.json records both hashes.
"""

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
NAME = "four_levels_he"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(run_id: str) -> dict:
    run = ROOT / "workspace/runs" / run_id
    report = json.loads((run / "run_report.json").read_text(encoding="utf-8"))
    if report["status"] != "ok":
        raise SystemExit(f"{run_id} ended with status {report['status']}; only an accepted deck is exported")
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        raise SystemExit("LibreOffice (soffice) was not found")
    output = ROOT / "output"
    output.mkdir(exist_ok=True)
    source, deck, pdf = run / report["file"], output / f"{NAME}.pptx", output / f"{NAME}.pdf"
    shutil.copyfile(source, deck)
    shutil.copyfile(source.with_suffix(".spec.json"), output / "outline.json")
    shutil.copyfile(source.with_suffix(".checks.json"), output / "checks.json")
    pdf.unlink(missing_ok=True)
    subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir", str(output), str(deck)], check=True, capture_output=True, timeout=180)
    slides = len(Presentation(str(deck)).slides)
    pages = len(re.findall(rb"/Type\s*/Page\b(?!s)", pdf.read_bytes()))
    if pages != slides:
        raise SystemExit(f"PDF has {pages} pages but the deck has {slides} slides")
    version = subprocess.run([soffice, "--version"], capture_output=True, text=True, timeout=60).stdout.split()[:2]
    record = {"run_id": run_id, "source_file": report["file"], "slides": slides, "pdf_pages": pages, "exporter": " ".join(version),
              "pptx_sha256": sha256(deck), "pdf_sha256": sha256(pdf)}
    (output / "export.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(json.dumps(export(sys.argv[1]), indent=2))
