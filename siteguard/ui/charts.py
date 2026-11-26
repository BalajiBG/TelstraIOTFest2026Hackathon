from typing import Optional

import pandas as pd
import plotly.graph_objects as go

from siteguard import TELEMATICS_LABEL
from siteguard.geo import circle_points, haversine_m
from siteguard.models import ConfidenceFactor, Site

BLUE, TEAL, CHARCOAL = "#0B5CAD", "#0FA3A3", "#2B2F36"


def _empty(message: str) -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=message, showarrow=False, font={"size": 14, "color": CHARCOAL})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    fig.update_layout(height=300, margin={"l": 10, "r": 10, "t": 10, "b": 10})
    return fig


def distribution_chart(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty("No incidents yet")
    df = df.sort_values("count")
    fig = go.Figure(go.Bar(x=df["count"], y=df["classification"].str.replace("_", " ").str.title(),
                           orientation="h", marker_color=TEAL))
    fig.update_layout(height=320, margin={"l": 10, "r": 10, "t": 10, "b": 10}, xaxis_title="Events (synthetic)")
    return fig


def trend_chart(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty("No history available")
    fig = go.Figure(go.Scatter(x=df["date"], y=df["alerts"], mode="lines+markers", line={"color": BLUE}))
    fig.update_layout(height=320, margin={"l": 10, "r": 10, "t": 10, "b": 10}, yaxis_title="Alerts per day (synthetic)")
    return fig


def factors_chart(factors: list[ConfidenceFactor]) -> go.Figure:
    if not factors:
        return _empty("Run a scenario to see confidence factors")
    names = [f.name for f in factors]
    fig = go.Figure()
    fig.add_trace(go.Bar(name="Maximum", x=names, y=[f.max_points for f in factors], marker_color="#D9DEE3"))
    fig.add_trace(go.Bar(name="Awarded", x=names, y=[f.points for f in factors], marker_color=TEAL))
    fig.update_layout(barmode="overlay", height=320, margin={"l": 10, "r": 10, "t": 10, "b": 10}, yaxis_title="Points")
    return fig


def _zoom(distance_m: float) -> float:
    km = distance_m / 1000
    return 13.3 if km < 1 else 12.2 if km < 5 else 10.5 if km < 15 else 9.0 if km < 40 else 8.0 if km < 80 else 7.0


def site_map(site: Site, telematics: Optional[dict], use_tiles: bool = True) -> go.Figure:
    """Geofence always; telematics marker, path and distance only when supplied."""
    glat, glon = circle_points(site.latitude, site.longitude, site.geofence_radius_m)
    lats, lons = [site.latitude], [site.longitude]
    dist = 0.0
    if telematics:
        lats.append(telematics["latitude"])
        lons.append(telematics["longitude"])
        dist = haversine_m(site.latitude, site.longitude, telematics["latitude"], telematics["longitude"])
    centre_lat, centre_lon = sum(lats) / len(lats), sum(lons) / len(lons)
    fig = go.Figure()
    trace = go.Scattermap if use_tiles else go.Scatter

    def xy(lat, lon):
        return {"lat": lat, "lon": lon} if use_tiles else {"x": lon, "y": lat}

    fig.add_trace(trace(**xy(glat, glon), mode="lines", line={"color": TEAL, "width": 3},
                        name=f"Geofence {site.geofence_radius_m} m (expected operating area)"))
    fig.add_trace(trace(**xy([site.latitude], [site.longitude]), mode="markers+text",
                        marker={"size": 11, "color": BLUE}, text=[site.name], textposition="top right",
                        name="Site centre (synthetic)"))
    if telematics:
        path = telematics.get("path") or [(site.latitude, site.longitude), (telematics["latitude"], telematics["longitude"])]
        fig.add_trace(trace(**xy([p[0] for p in path], [p[1] for p in path]), mode="lines",
                            line={"color": "#C0392B", "width": 2, "dash": "dash"} if not use_tiles else {"color": "#C0392B", "width": 2},
                            name="Synthetic telematics path"))
        fig.add_trace(trace(**xy([telematics["latitude"]], [telematics["longitude"]]), mode="markers",
                            marker={"size": 13, "color": "#C0392B"},
                            name=f"{TELEMATICS_LABEL} (about {dist / 1000:.1f} km from site centre)"))
    fig.update_layout(height=430, margin={"l": 0, "r": 0, "t": 0, "b": 0}, legend={"orientation": "h", "y": -0.1})
    if use_tiles:
        fig.update_layout(map={"style": "open-street-map", "center": {"lat": centre_lat, "lon": centre_lon}, "zoom": _zoom(dist or 500)})
    else:
        fig.update_xaxes(title="Longitude (synthetic)")
        fig.update_yaxes(title="Latitude (synthetic)", scaleanchor="x", scaleratio=1)
    return fig
