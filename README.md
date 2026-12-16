# NBA & NFL Player Probability Board

A static page (no build step). `index.html` + `dash-shim.js` read the CSV files in `data/` and compute everything in the browser.

- `data/*.csv` are refreshed daily by a scheduled Claude task, which commits the new files; Netlify then redeploys automatically.
- `data/meta.json` holds the "Data last refreshed" stamp shown at the top of the page.
- Netlify settings: no build command, publish directory is the repo root.

Stats are for reference only. Sources: Basketball-Reference, ESPN, NFL.com, public injury reports.
