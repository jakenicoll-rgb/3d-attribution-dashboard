#!/usr/bin/env python3
"""
Export the 3D campaign attribution view to a single static HTML file
for GitHub Pages or any static hosting. No server required for viewers.

Usage:
  python3 export_static_3d.py [path/to/attribution.csv]
  # Uses WATERFALL_CSV env or default path if no arg.

Output:
  docs/index.html  (ready for GitHub Pages: enable Pages from main branch, /docs folder)
"""

import os
import sys
from pathlib import Path

# Optional: set CSV path before importing app
if len(sys.argv) > 1:
    os.environ["WATERFALL_CSV"] = os.path.abspath(sys.argv[1])

from app import (
    app,
    load_data,
    data_3d_bars,
    plotly_3d_surface,
    plotly_3d_wireframe_mesh,
    plotly_3d_scatter_lines,
    plotly_3d_bars,
    HTML_3D_TEMPLATE,
)
from flask import render_template_string


def main():
    from app import CSV_PATH
    csv_path = CSV_PATH
    if not csv_path or not os.path.isfile(csv_path):
        print("CSV not found. Usage: python3 export_static_3d.py [path/to/attribution.csv]")
        print("Or set WATERFALL_CSV to your CSV path.")
        sys.exit(1)

    print(f"Loading data from {csv_path}")
    df = load_data()
    bars_3d = data_3d_bars(df)
    print(f"Exporting 3D page with {len(bars_3d)} campaign bars...")

    plotly_surface = plotly_3d_surface(df)
    plotly_wireframe = plotly_3d_wireframe_mesh(df)
    plotly_scatter = plotly_3d_scatter_lines(df)
    plotly_3d_bar = plotly_3d_bars(df)

    with app.app_context():
        html = render_template_string(
            HTML_3D_TEMPLATE,
            bars_3d_json=bars_3d,
            plotly_surface=plotly_surface,
            plotly_wireframe=plotly_wireframe,
            plotly_scatter=plotly_scatter,
            plotly_3d_bar=plotly_3d_bar,
        )

    out_dir = Path(__file__).resolve().parent / "docs"
    out_dir.mkdir(exist_ok=True)
    out_file = out_dir / "index.html"
    out_file.write_text(html, encoding="utf-8")
    print(f"Written {out_file}")
    print("Host on GitHub Pages: push repo, then Settings → Pages → Source: Deploy from branch → main → /docs.")


if __name__ == "__main__":
    main()
