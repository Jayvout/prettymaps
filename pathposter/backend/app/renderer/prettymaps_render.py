"""Render a Strava route on a PrettyMaps basemap."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def _ensure_prettymaps(prettymaps_path: str | None) -> None:
    if prettymaps_path:
        root = Path(prettymaps_path).resolve()
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))


def render_poster(
    *,
    center_lat: float,
    center_lon: float,
    radius_km: float,
    route_points: list[list[float]],
    preset: str = "default",
    route_color: str = "#FF5E5B",
    route_width: float = 2.5,
    output_path: Path,
    prettymaps_path: str | None = None,
    dpi: int = 120,
) -> Path:
    _ensure_prettymaps(prettymaps_path)
    import prettymaps  # noqa: WPS433 — loaded after path setup

    plt.ioff()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # show=True keeps the figure alive (show=False closes it before we can overlay)
    plot = prettymaps.plot(
        (center_lat, center_lon),
        preset=preset,
        radius=radius_km,
        circle=False,
        show=True,
        save_as=None,
        logging=False,
    )

    ax = plot.ax
    if route_points and len(route_points) > 1:
        lats = [p[0] for p in route_points]
        lons = [p[1] for p in route_points]
        ax.plot(
            lons,
            lats,
            color=route_color,
            linewidth=route_width,
            solid_capstyle="round",
            zorder=100,
        )
        ax.scatter([lons[0]], [lats[0]], c="#2ecc71", s=40, zorder=101, edgecolors="white", linewidths=0.8)
        ax.scatter([lons[-1]], [lats[-1]], c=route_color, s=40, zorder=101, edgecolors="white", linewidths=0.8)

    plot.fig.savefig(output_path, dpi=dpi, bbox_inches="tight", facecolor=plot.fig.get_facecolor())
    plt.close(plot.fig)
    return output_path
