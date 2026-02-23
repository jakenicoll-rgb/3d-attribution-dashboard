# Attribution Waterfall Dashboard

Local dashboard of **Plotly** and **Altair** waterfall-style charts from your causal graph attribution CSV.

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
python3 app.py
```

Open **http://127.0.0.1:5000** in your browser.

## Data

By default the app loads:

`/Users/jakenicoll/Desktop/causalgraph_export_attribution_waterfall.csv`

To use another file, set the env var before running:

```bash
WATERFALL_CSV=/path/to/your/file.csv python3 app.py
```

## Charts (10 variants)

1. **Lift attribution** — Plotly vertical waterfall (top positive/negative lift + others)
2. **Cost attribution** — Plotly vertical waterfall (top cost items)
3. **Lift → ROI** — Plotly waterfall of lift contribution
4. **Physics vs AI** — Plotly waterfall (physics vs AI totals)
5. **Lift horizontal** — Plotly horizontal waterfall
6. **Cost horizontal** — Plotly horizontal waterfall
7. **Lift by segment** — Altair stacked bar (waterfall-style)
8. **Cost by segment** — Altair stacked bar
9. **Cumulative lift** — Altair bridge/area chart
10. **Cumulative cost** — Altair bridge/area chart

Data is aggregated to the top N items per chart (configurable via `TOP_N` in `app.py`) so the page stays fast with large CSVs.

---

## Hosting the 3D view so others can view and interact

The **3D campaign view** (click any bar to see the campaign, drag to rotate, slow pulse on selection) can be shipped as a **single static HTML file**. No server is needed for viewers—they just open the page in a browser.

### 1. Export the static 3D page

From the project directory, run:

```bash
pip install -r requirements.txt   # if you haven't already
python3 export_static_3d.py path/to/your/attribution_waterfall.csv
```

This writes **`docs/index.html`** with your data baked in. (If you omit the CSV path, it uses `WATERFALL_CSV` or the default path from `app.py`.)

### 2. Push the repo to GitHub

If the project isn’t a git repo yet:

```bash
git init
git add app.py export_static_3d.py requirements.txt README.md docs/
git commit -m "Add 3D attribution dashboard and static export"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git push -u origin main
```

(Replace `YOUR_USERNAME` and `YOUR_REPO` with your GitHub username and repo name.)

### 3. Turn on GitHub Pages

1. On GitHub, open your repo → **Settings** → **Pages**.
2. Under **Build and deployment**, **Source** choose **Deploy from a branch**.
3. **Branch**: `main` (or `master`) — **Folder**: `/docs`.
4. Save. After a minute or two, the site will be at:

   **`https://YOUR_USERNAME.github.io/YOUR_REPO/`**

Anyone with the link can open it and use the 3D view (rotate, zoom, click bars, see campaign details and the slow pulse on the selected bar). The data in the page is the snapshot from when you ran `export_static_3d.py`; re-run the script and push updated `docs/index.html` to refresh.

### 4. (Optional) Deploy the full Flask app

To host the **entire app** (2D dashboard + 3D view and live CSV loading) on a free host:

- **Render**: New → Web Service → connect the repo. Build: `pip install -r requirements.txt`, Start: `gunicorn app:app` (add `gunicorn` to `requirements.txt`). Set env var `WATERFALL_CSV` if your CSV is provided another way.
- **Railway / Fly.io**: Same idea—point at the repo, install deps, run `python app.py` or `gunicorn app:app`.

For “share a link so others can view and interact with the 3D graph,” **GitHub Pages + static export** is usually enough and requires no server.
