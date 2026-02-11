from flask import Flask, render_template, request, jsonify
import pandas as pd
import json
import os
import numpy as np

app = Flask(__name__)

# ---------------- LOAD DATA FUNCTION ----------------
def load_station_data(station):

    files = []

    if station == "All":
        files = [
            ("darakhshan_patrol_data.csv", "darakhshan_beats.geojson"),
            ("sahil_patrol_data.csv", "sahil_beats.geojson"),
        ]
    elif station == "Darakshan":
        files = [("darakhshan_patrol_data.csv", "darakhshan_beats.geojson")]
    elif station == "Sahil":
        files = [("sahil_patrol_data.csv", "sahil_beats.geojson")]

    dfs = []
    combined_geojson = {"type": "FeatureCollection", "features": []}

    for csv_file, geo_file in files:

        if os.path.exists(csv_file):
            df = pd.read_csv(csv_file)
            df.columns = df.columns.str.strip()

            df["Incident_Date"] = pd.to_datetime(
                df["Incident_Date"],
                dayfirst=True,
                errors="coerce"
            )

            dfs.append(df)

        if os.path.exists(geo_file):
            with open(geo_file, "r", encoding="utf-8") as f:
                geo = json.load(f)
                combined_geojson["features"].extend(geo["features"])

    if dfs:
        df = pd.concat(dfs, ignore_index=True)
    else:
        return None, None

    np.random.seed(42)
    df["TimeBlock"] = np.random.choice(
        ["Morning", "Afternoon", "Evening", "Night"],
        size=len(df)
    )

    return df, combined_geojson


# ---------------- HOME ----------------
@app.route("/")
def index():
    return render_template("map.html")


# ---------------- API ENDPOINT ----------------
@app.route("/get_data")
def get_data():

    station = request.args.get("station", "All")
    time_sel = request.args.get("time", "All")
    day_sel = request.args.get("day", "All")
    tier_sel = request.args.get("tier", "All")

    df, geojson = load_station_data(station)

    if df is None:
        return jsonify({"hotspots": [], "geojson": geojson})

    # FILTER TIME
    if time_sel != "All":
        df = df[df["TimeBlock"] == time_sel]

    # FILTER DAY
    if day_sel == "Weekday":
        df = df[df["Incident_Date"].dt.weekday < 5]
    elif day_sel == "Weekend":
        df = df[df["Incident_Date"].dt.weekday >= 5]

    if df.empty:
        return jsonify({"hotspots": [], "geojson": geojson})

    hotspots = (
        df.groupby(["Incident_Place", "Latitude", "Longitude"])
        .size()
        .reset_index(name="count")
    )

    hotspots = hotspots.sort_values("count", ascending=False).reset_index(drop=True)
    total = len(hotspots)

    def assign_tier(idx):
        if idx < total * 0.20:
            return "Tier-1"
        elif idx < total * 0.50:
            return "Tier-2"
        else:
            return "Tier-3"

    hotspots["tier"] = hotspots.index.map(assign_tier)

    if tier_sel != "All":
        hotspots = hotspots[hotspots["tier"] == tier_sel]

    points = []

    for _, r in hotspots.iterrows():
        points.append({
            "lat": float(r["Latitude"]),
            "lng": float(r["Longitude"]),
            "count": int(r["count"]),
            "tier": r["tier"],
            "place": r["Incident_Place"]
        })

    return jsonify({
        "hotspots": points,
        "geojson": geojson
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)