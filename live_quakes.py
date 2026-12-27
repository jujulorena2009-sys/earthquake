import time
from datetime import datetime, timezone
import requests
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
import cartopy.crs as ccrs
import cartopy.feature as cfeature

USGS_URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson"
POLL_INTERVAL_SEC = 60


def fetch_earthquakes(timeout: int = 10) -> list[dict]:
    resp = requests.get(USGS_URL, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()

    quakes = []
    for feat in data.get("features", []):
        props = feat.get("properties", {})
        geom = feat.get("geometry", {})
        coords = geom.get("coordinates", [])
        if len(coords) < 2:
            continue

        lon, lat = coords[0], coords[1]
        depth = coords[2] if len(coords) > 2 else 0.0
        mag = props.get("mag")
        if mag is None or mag < 0:
            continue

        quakes.append({
            "lon": float(lon),
            "lat": float(lat),
            "depth": float(depth),
            "mag": float(mag),
            "place": props.get("place", "Unknown"),
            "time_ms": props.get("time", 0),
        })
    return quakes


def mag_to_size(mag: float) -> float:
    # Crescimento não-linear para destacar terremotos fortes sem sumir com os fracos
    return max(12.0, (mag ** 2.3) * 1.8)


def main():
    fig, ax = plt.subplots(
        figsize=(12, 6),
        subplot_kw={"projection": ccrs.PlateCarree()},
    )
    fig.canvas.manager.set_window_title("Earthquake Live Map (USGS)")

    # Contorno real de continentes, oceanos e fronteiras
    ax.add_feature(cfeature.OCEAN, facecolor="#dce9f5")
    ax.add_feature(cfeature.LAND, facecolor="#f2efe9")
    ax.add_feature(cfeature.COASTLINE, linewidth=0.6, edgecolor="#444444")
    ax.add_feature(cfeature.BORDERS, linewidth=0.35, linestyle=":", edgecolor="#777777")

    scatter = ax.scatter(
        [], [], s=[], c=[],
        cmap="inferno_r", alpha=0.75,
        edgecolors="black", linewidths=0.4,
        transform=ccrs.PlateCarree(),
        zorder=5,
    )
    cbar = plt.colorbar(scatter, ax=ax, shrink=0.75)
    cbar.set_label("Profundidade (km)")

    ax.set_global()
    gl = ax.gridlines(draw_labels=True, linestyle="--", alpha=0.35)
    gl.top_labels = False
    gl.right_labels = False

    last_update_text = ax.text(
        0.01, 0.98, "", transform=ax.transAxes, va="top", ha="left",
        fontsize=9, bbox=dict(boxstyle="round,pad=0.3", facecolor="white", alpha=0.85),
        zorder=10,
    )

    state = {"last_fetch": 0.0, "quakes": []}

    def update(_frame):
        now = time.monotonic()
        if now - state["last_fetch"] >= POLL_INTERVAL_SEC or not state["quakes"]:
            try:
                state["quakes"] = fetch_earthquakes()
                state["last_fetch"] = now
                status = "OK"
            except requests.RequestException as exc:
                status = f"Erro de rede: {exc.__class__.__name__}"

            quakes = state["quakes"]
            if quakes:
                lons = [q["lon"] for q in quakes]
                lats = [q["lat"] for q in quakes]
                sizes = [mag_to_size(q["mag"]) for q in quakes]
                depths = [max(0.0, q["depth"]) for q in quakes]

                offsets = list(zip(lons, lats))
                scatter.set_offsets(offsets)
                scatter.set_sizes(sizes)
                scatter.set_array(depths)

            ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
            last_update_text.set_text(
                f"Eventos (24h): {len(state['quakes'])} | Poll: {POLL_INTERVAL_SEC}s | {status} | {ts}"
            )
            ax.set_title("Earthquake Live Map — Últimas 24h (USGS)")

        return scatter, last_update_text

    ani = FuncAnimation(fig, update, interval=1000, blit=False, cache_frame_data=False)
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()
    