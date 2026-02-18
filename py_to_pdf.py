#!/usr/bin/env python3
"""
Convert a Python source file to a syntax-highlighted PDF,
including any matplotlib plot outputs.
Usage: python py_to_pdf.py <path_to_python_file>
       python py_to_pdf.py  (will prompt for path)
"""

import sys
import subprocess
from pathlib import Path


def ensure_dependencies():
    """Install required packages if missing."""
    try:
        import reportlab
        import pygments
        import matplotlib
    except ImportError:
        print("Installing dependencies (reportlab, pygments, matplotlib)...")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "reportlab", "pygments", "matplotlib", "--quiet"]
        )


def capture_plots(py_path: Path) -> list:
    """
    Execute the Python file in an isolated subprocess with matplotlib's
    Agg (non-interactive) backend. Returns a list of PNG image bytes,
    one per figure that was created.
    Uses a temp file to transfer figure data so stdout pollution
    (e.g. Intel MKL warnings) cannot corrupt the binary payload.
    """
    import tempfile
    import os

    tmp = tempfile.NamedTemporaryFile(suffix=".pkl", delete=False)
    tmp.close()
    tmp_path = tmp.name

    capture_script = f"""
import sys
import io
import pickle
import os

# Force Agg backend before any other matplotlib import
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

_figures = []

def _patched_show(*args, **kwargs):
    for fig_num in plt.get_fignums():
        fig = plt.figure(fig_num)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
        buf.seek(0)
        _figures.append(buf.read())
    plt.close("all")

plt.show = _patched_show

os.chdir({str(py_path.parent)!r})
with open({str(py_path)!r}, "r") as _f:
    exec(compile(_f.read(), {str(py_path)!r}, "exec"),
         {{"__name__": "__main__", "__file__": {str(py_path)!r}}})

_patched_show()  # catch figures never passed to show()

# Write to temp file — keeps stdout clean of binary data
with open({tmp_path!r}, "wb") as _out:
    pickle.dump(_figures, _out)
"""

    try:
        result = subprocess.run(
            [sys.executable, "-c", capture_script],
            capture_output=True,
            cwd=str(py_path.parent),
            env={**os.environ, "MPLBACKEND": "Agg"},
        )

        stderr_output = result.stderr.decode(errors="replace")
        if result.returncode != 0:
            raise RuntimeError(f"Error running script:\n{stderr_output}")

        # Surface any unexpected warnings (suppress known noise)
        for line in stderr_output.strip().splitlines():
            if not any(skip in line for skip in ["MKL WARNING", "Intel", "AVX",
                                                   "DeprecationWarning", "UserWarning",
                                                   "FutureWarning"]):
                print(f"  [script]: {line}")

        import pickle
        with open(tmp_path, "rb") as f:
            return pickle.load(f)

    except Exception as e:
        raise RuntimeError(str(e))
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def convert_py_to_pdf(py_path: str, include_plots: bool = True) -> str:
    """Convert a Python file to a syntax-highlighted PDF with optional plot output."""
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, HRFlowable
    from reportlab.lib import colors
    from pygments import lex
    from pygments.lexers import PythonLexer
    from pygments.token import (
        Token, Keyword, Name, String, Number, Operator,
        Comment, Punctuation
    )
    import io

    py_path = Path(py_path).resolve()

    if not py_path.exists():
        raise FileNotFoundError(f"File not found: {py_path}")
    if py_path.suffix != ".py":
        raise ValueError(f"Expected a .py file, got: {py_path.suffix}")

    pdf_path = py_path.with_suffix(".pdf")

    with open(py_path, "r", encoding="utf-8") as f:
        source_code = f.read()

    # ── Capture plots ────────────────────────────────────────────────────────
    plot_images = []
    if include_plots:
        print("Running script to capture plots...")
        try:
            plot_images = capture_plots(py_path)
            if plot_images:
                print(f"  Captured {len(plot_images)} plot(s).")
            else:
                print("  No plots detected.")
        except RuntimeError as e:
            print(f"  Warning: {e}\n  Continuing without plots.")

    # ── Colour scheme (VS Code Dark+ inspired) ──────────────────────────────
    BG_COLOR      = "#1e1e1e"
    DEFAULT_COLOR = "#d4d4d4"

    TOKEN_COLORS = {
        Token:                  DEFAULT_COLOR,
        Keyword:                "#569cd6",
        Keyword.Namespace:      "#c586c0",
        Keyword.Type:           "#4ec9b0",
        Name.Builtin:           "#4ec9b0",
        Name.Builtin.Pseudo:    "#569cd6",
        Name.Function:          "#dcdcaa",
        Name.Function.Magic:    "#dcdcaa",
        Name.Class:             "#4ec9b0",
        Name.Decorator:         "#dcdcaa",
        Name.Exception:         "#4ec9b0",
        String:                 "#ce9178",
        String.Doc:             "#6a9955",
        String.Escape:          "#d7ba7d",
        Number:                 "#b5cea8",
        Operator:               "#d4d4d4",
        Operator.Word:          "#569cd6",
        Punctuation:            "#d4d4d4",
        Comment:                "#6a9955",
        Comment.Single:         "#6a9955",
        Comment.Multiline:      "#6a9955",
    }

    def get_color(ttype):
        while ttype is not None:
            if ttype in TOKEN_COLORS:
                return TOKEN_COLORS[ttype]
            ttype = ttype.parent
        return DEFAULT_COLOR

    def escape(text):
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def preserve_spaces(text):
        return text.replace(" ", "\u00a0")

    # ── Build per-line rich-text markup ─────────────────────────────────────
    lines = [""]
    tokens = list(lex(source_code, PythonLexer()))

    for ttype, value in tokens:
        color = get_color(ttype)
        use_bold = str(ttype).startswith("Token.Keyword")
        font = "Courier-Bold" if use_bold else "Courier"

        parts = value.split("\n")
        for i, part in enumerate(parts):
            if i > 0:
                lines.append("")
            if part:
                safe = preserve_spaces(escape(part))
                lines[-1] += f'<font name="{font}" color="{color}">{safe}</font>'

    # ── ReportLab styles ─────────────────────────────────────────────────────
    PAGE_W = letter[0] - 1.2 * inch  # usable width

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
    )

    title_style = ParagraphStyle(
        "FileTitle",
        fontName="Courier-Bold",
        fontSize=13,
        leading=18,
        textColor=colors.HexColor("#cccccc"),
        backColor=colors.HexColor("#2d2d2d"),
        leftIndent=6,
        spaceAfter=2,
    )

    code_style = ParagraphStyle(
        "Code",
        fontName="Courier",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor(DEFAULT_COLOR),
        backColor=colors.HexColor(BG_COLOR),
        leftIndent=6,
        rightIndent=6,
        spaceBefore=0,
        spaceAfter=0,
    )

    section_style = ParagraphStyle(
        "SectionLabel",
        fontName="Courier-Bold",
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#cccccc"),
        backColor=colors.HexColor("#2d2d2d"),
        leftIndent=6,
        spaceBefore=10,
        spaceAfter=4,
    )

    # ── Assemble PDF story ───────────────────────────────────────────────────
    story = []

    # Title
    story.append(Paragraph(py_path.name, title_style))
    story.append(Spacer(1, 4))

    # Source code
    for line in lines:
        content = line if line.strip() else "\u00a0"
        story.append(Paragraph(content, code_style))

    # Plot outputs
    if plot_images:
        story.append(Spacer(1, 16))
        story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#444444")))
        story.append(Spacer(1, 6))
        story.append(Paragraph("▶ Plot Output", section_style))
        story.append(Spacer(1, 8))

        for idx, img_bytes in enumerate(plot_images):
            if len(plot_images) > 1:
                story.append(Paragraph(f"Figure {idx + 1}", section_style))
                story.append(Spacer(1, 4))

            img_buf = io.BytesIO(img_bytes)
            img = Image(img_buf)

            # Scale image to fit page width while preserving aspect ratio
            aspect = img.imageHeight / float(img.imageWidth)
            img.drawWidth  = PAGE_W
            img.drawHeight = PAGE_W * aspect

            story.append(img)
            if idx < len(plot_images) - 1:
                story.append(Spacer(1, 12))

    doc.build(story)
    return str(pdf_path)


if __name__ == "__main__":
    ensure_dependencies()

    if len(sys.argv) == 2:
        input_path = sys.argv[1]
    else:
        input_path = input("Enter the path to the Python file: ").strip()

    if not input_path:
        print("Error: No file path provided.")
        sys.exit(1)

    try:
        output_path = convert_py_to_pdf(input_path)
        print(f"PDF saved to: {output_path}")
    except (FileNotFoundError, ValueError, RuntimeError) as e:
        print(f"Error: {e}")
        sys.exit(1)