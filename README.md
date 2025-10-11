Smart Tourist Path Planner

AI-powered web app to plan and optimize travel routes across Canada.

Tech Stack
- Frontend: HTML, CSS, JavaScript, Leaflet
- Backend: Python Flask
- Map & Routing: OSMnx + NetworkX (A*)
- DB: SQLite (Flask-SQLAlchemy)

Setup (Windows PowerShell)
```powershell
# From project root
python -m venv .venv
. .venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:FLASK_APP = "app.py"
python app.py
```

Open http://localhost:5000.

Notes
- First run will create app.db in project root.
- Routing builds a driving graph for the bounding box around selected points. Internet access required to download OSM data.
- If GeoPandas install is heavy on Windows, try:
```powershell
pip install --only-binary=:all: shapely pyproj rtree fiona
```
Then reinstall geopandas.


