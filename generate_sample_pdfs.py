"""Generate small, valid PDF lesson-plan handouts for the sample demo lessons.

Uses only the Python standard library. Run: python generate_sample_pdfs.py
"""
import os

import config
from store import SAMPLE_LESSONS, sample_pdf_name

SAMPLE_DIR = os.path.join(config.BASE_DIR, "sample_plans")


def _escape(text):
    # Strip non-ASCII so the built-in Helvetica / WinAnsiEncoding renders cleanly.
    text = (text or "").encode("ascii", "replace").decode("ascii")
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap(text, width=88):
    out = []
    for paragraph in (text or "").splitlines():
        words = paragraph.split()
        if not words:
            out.append("")
            continue
        line = ""
        for word in words:
            candidate = (line + " " + word).strip()
            if len(candidate) > width and line:
                out.append(line)
                line = word
            else:
                line = candidate
        if line:
            out.append(line)
    return out


def make_pdf(title, lines):
    """Build a minimal multi-page PDF from (text, font_key, size) tuples."""
    pages = []
    cmds = []
    y = 742
    for text, font, size in lines:
        leading = size + 5
        wrapped = _wrap(text, int(92 * 11 / max(size, 9)))
        for row in wrapped or [""]:
            if y < 64:
                pages.append("\n".join(cmds))
                cmds = []
                y = 742
            cmds.append("BT /%s %d Tf 54 %d Td (%s) Tj ET" % (font, size, y, _escape(row)))
            y -= leading
        y -= 6
    pages.append("\n".join(cmds))

    num_pages = len(pages)
    font1 = 3 + 2 * num_pages
    font2 = font1 + 1
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        ("<< /Type /Pages /Kids [%s] /Count %d >>" % (
            " ".join("%d 0 R" % (3 + 2 * i) for i in range(num_pages)), num_pages
        )).encode("ascii"),
    ]
    for i, stream in enumerate(pages):
        page_num = 3 + 2 * i
        content_num = page_num + 1
        objects.append((
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            "/Resources << /Font << /F1 %d 0 R /F2 %d 0 R >> >> "
            "/Contents %d 0 R >>" % (font1, font2, content_num)
        ).encode("ascii"))
        raw = (stream + "\n").encode("ascii")
        objects.append(("<< /Length %d >>\nstream\n" % len(raw)).encode("ascii") + raw + b"endstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += ("%d 0 obj\n" % idx).encode("ascii") + obj + b"\nendobj\n"
    xref_pos = len(out)
    out += ("xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)).encode("ascii")
    for off in offsets[1:]:
        out += ("%010d 00000 n \n" % off).encode("ascii")
    out += ("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1, xref_pos
    )).encode("ascii")
    return bytes(out)


def build_lines(lesson):
    lines = [
        ("LESSON PLAN", "F2", 10),
        (lesson["title"], "F2", 18),
        ("Grade %s  |  %s  |  %s" % (lesson["grade"], lesson["subject"], lesson["duration"]), "F1", 10),
        ("Topic: %s" % lesson["topic"], "F1", 10),
        ("Cross-curriculum: %s" % ", ".join(lesson["crossCurriculum"]), "F1", 10),
        ("Shared by %s" % lesson["author"], "F1", 10),
        ("", "F1", 10),
        ("Lesson Summary & Objectives", "F2", 13),
    ]
    for para in lesson["description"].split("\n\n"):
        lines.append((para.strip(), "F1", 11))
    return lines


def main():
    os.makedirs(SAMPLE_DIR, exist_ok=True)
    for lesson in SAMPLE_LESSONS:
        name = sample_pdf_name(lesson["title"])
        path = os.path.join(SAMPLE_DIR, name)
        with open(path, "wb") as f:
            f.write(make_pdf(lesson["title"], build_lines(lesson)))
        print("Wrote", path)


if __name__ == "__main__":
    main()
