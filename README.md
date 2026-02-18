# PyToPDF

Convert any Python script into a syntax-highlighted PDF — including its matplotlib plot outputs.

## Features

- **Syntax highlighting** using a VS Code Dark+ inspired colour scheme
- **Automatic plot capture** — runs your script and embeds any `matplotlib` figures directly into the PDF
- **Zero config** — dependencies are auto-installed on first run
- **Flexible input** — pass the file path as an argument or enter it interactively

## Output

The generated PDF contains:
1. The filename as a header
2. The full syntax-highlighted source code
3. A **"Plot Output"** section with each `matplotlib` figure embedded at full page width (if any are produced)

The PDF is saved in the **same directory** as the input file, with the same name and a `.pdf` extension.

## Requirements

- Python 3.7+
- The following packages (auto-installed if missing):
  - [`reportlab`](https://pypi.org/project/reportlab/)
  - [`pygments`](https://pypi.org/project/Pygments/)
  - [`matplotlib`](https://pypi.org/project/matplotlib/)

## Installation

Just download the script — no installation needed.

```bash
git clone https://github.com/your-username/PyToPDF.git
cd PyToPDF
```

## Usage

**Interactive mode** (prompts for the file path):
```bash
python py_to_pdf.py
```

**Command-line mode:**
```bash
python py_to_pdf.py /path/to/your/script.py
```

**Example:**
```
$ python py_to_pdf.py ~/Documents/hw5_trajectory_gen.py
Running script to capture plots...
  Captured 3 plot(s).
PDF saved to: ~/Documents/hw5_trajectory_gen.pdf
```

## Syntax Highlighting Colours

The colour scheme mirrors VS Code's Dark+ theme:

| Token Type | Colour |
|---|---|
| Keywords (`def`, `class`, `if`, ...) | Blue |
| `import` / `from` | Purple |
| Function & method names | Yellow |
| Strings | Orange |
| Comments & docstrings | Green |
| Built-ins, class names, exceptions | Teal |
| Numbers | Light green |

## Plot Capture Notes

- Your script is **executed in a subprocess** to capture plots, so any side effects (file writes, network calls, etc.) will occur — be mindful of this.
- Works with both explicit `plt.show()` calls and scripts that create figures without calling `show()`.
- If your script produces no `matplotlib` figures, the plot section is simply omitted.
- Scripts that don't use `matplotlib` at all are handled cleanly.

## License

MIT