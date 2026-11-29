"""
Audit mahsul_db tables, PostGIS, climate row breakdown (21,918 vs 109,590),
and all registered Flask routes. Read-only.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import text
from app import create_app
from app.database.connection import db

app = create_app()

with app.app_context():
    dbname = db.session.execute(text("SELECT current_database()")).scalar()
    postgis = db.session.execute(text("SELECT PostGIS_Version()")).scalar()
    print(f"Database: {dbname} | PostGIS: {postgis}")

    tables = db.session.execute(
        text("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
    ).fetchall()
    print(f"\nTables ({len(tables)}):")
    for (t,) in tables:
        cnt = db.session.execute(text(f'SELECT COUNT(*) FROM "{t}"')).scalar()
        print(f"  {t:28s}: {cnt}")

    print("\nClimate breakdown by city (explaining 21,918 vs 109,590):")
    rows = db.session.execute(text("""
        SELECT rl.city, COUNT(rc.id) AS total_rows,
               COUNT(DISTINCT rc.at) AS distinct_dates,
               COUNT(DISTINCT rc.metric) AS distinct_metrics,
               MIN(rc.at)::date AS min_date,
               MAX(rc.at)::date AS max_date
        FROM regional_climate rc
        LEFT JOIN regional_locations rl ON rc.location_id = rl.id
        GROUP BY rl.city
        ORDER BY rl.city
    """)).fetchall()
    for r in rows:
        print(f"  {str(r[0]):15s}: rows={r[1]} distinct_dates={r[2]} metrics={r[3]} range={r[4]}..{r[5]}")

    metrics = db.session.execute(text("SELECT metric, COUNT(*) FROM regional_climate GROUP BY metric ORDER BY metric")).fetchall()
    print("  Metrics:", [(m[0], m[1]) for m in metrics])

    print("\nDataset Registry:")
    from app.database.models import DatasetRegistry
    for d in db.session.query(DatasetRegistry).order_by(DatasetRegistry.name).all():
        print(f"  {d.name}: rows={d.row_count} license={d.license} url={d.source_url}")

    print("\nRegistered Routes:")
    rules = sorted(app.url_map.iter_rules(), key=lambda x: x.rule)
    for r in rules:
        if r.endpoint == "static":
            continue
        methods = ",".join(sorted(m for m in r.methods if m not in ("HEAD", "OPTIONS")))
        print(f"  {methods:10s} {r.rule}")
