from typing import Optional

import pandas as pd
import plotly.graph_objects as go

from siteguard import TELEMATICS_LABEL
from siteguard.geo import circle_points, haversine_m
from siteguard.models import ConfidenceFactor, Site

BLUE, TEAL, CHARCOAL, RED, AMBER = "#0B5CAD", "#0FA3A3", "#2B2F36", "#C0392B", "#E08E0B"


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


def _closed(points: list[tuple[float, float]]) -> tuple[list[float], list[float]]:
    pts = list(points) + [points[0]]
    return [p[0] for p in pts], [p[1] for p in pts]


def site_map(site: Site, telematics: Optional[dict], use_tiles: bool = True,
             outage_areas: Optional[list[list[tuple[float, float]]]] = None) -> go.Figure:
    """Geofence always. Telematics area, marker and straight-line displacement only when supplied."""
    glat, glon = circle_points(site.latitude, site.longitude, site.geofence_radius_m)
    lats, lons = [site.latitude], [site.longitude]
    dist = 0.0
    if telematics:
        lats.append(telematics["latitude"])
        lons.append(telematics["longitude"])
        dist = haversine_m(site.latitude, site.longitude, telematics["latitude"], telematics["longitude"])
    trace = go.Scattermap if use_tiles else go.Scatter

    def xy(lat: list[float], lon: list[float]) -> dict:
        return {"lat": lat, "lon": lon} if use_tiles else {"x": lon, "y": lat}

    fig = go.Figure()
    for idx, area in enumerate(outage_areas or []):
        if len(area) >= 3:
            alat, alon = _closed(area)
            fig.add_trace(trace(**xy(alat, alon), mode="lines", line={"color": AMBER, "width": 2},
                                name="Current outage area (Network Availability)", showlegend=idx == 0))
    fig.add_trace(trace(**xy(glat, glon), mode="lines", line={"color": TEAL, "width": 3},
                        name=f"Geofence {site.geofence_radius_m} m (expected operating area)"))
    fig.add_trace(trace(**xy([site.latitude], [site.longitude]), mode="markers+text",
                        marker={"size": 11, "color": BLUE}, text=[site.name], textposition="top right",
                        name="Site centre (synthetic)"))
    if telematics:
        boundary = telematics.get("boundary") or []
        if len(boundary) >= 3:
            blat, blon = _closed(boundary)
        elif telematics.get("radius_m"):
            blat, blon = circle_points(telematics["latitude"], telematics["longitude"], float(telematics["radius_m"]))
        else:
            blat, blon = [], []
        if blat:
            fig.add_trace(trace(**xy(blat, blon), mode="lines", line={"color": RED, "width": 2},
                                name="Synthetic telematics area"))
        fig.add_trace(trace(**xy([site.latitude, telematics["latitude"]], [site.longitude, telematics["longitude"]]),
                            mode="lines", line={"color": RED, "width": 1},
                            name="Approximate straight-line displacement (not a recorded route)"))
        fig.add_trace(trace(**xy([telematics["latitude"]], [telematics["longitude"]]), mode="markers",
                            marker={"size": 13, "color": RED},
                            name=f"{TELEMATICS_LABEL} (about {dist / 1000:.1f} km from site centre)"))
    fig.update_layout(height=430, margin={"l": 0, "r": 0, "t": 0, "b": 0}, legend={"orientation": "h", "y": -0.1})
    if use_tiles:
        fig.update_layout(map={"style": "open-street-map",
                               "center": {"lat": sum(lats) / len(lats), "lon": sum(lons) / len(lons)},
                               "zoom": _zoom(max(dist, 6000 if outage_areas else 500))})
    else:
        fig.update_xaxes(title="Longitude (synthetic)")
        fig.update_yaxes(title="Latitude (synthetic)", scaleanchor="x", scaleratio=1)
    return fig


PALETTE = [BLUE, TEAL, "#5B8DEF", AMBER, "#7A8699", RED, "#2E7D5B", CHARCOAL]


def stacked_trend_chart(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty("No history available")
    fig = go.Figure()
    for idx, cause in enumerate(sorted(df["cause"].unique())):
        part = df[df["cause"] == cause]
        fig.add_trace(go.Bar(x=part["date"], y=part["alerts"], name=cause, marker_color=PALETTE[idx % len(PALETTE)]))
    fig.update_layout(barmode="stack", height=340, margin={"l": 10, "r": 10, "t": 10, "b": 10},
                      yaxis_title="Unreachable alerts per day", legend={"orientation": "h", "y": -0.18})
    return fig


def donut_chart(df: pd.DataFrame) -> go.Figure:
    if df.empty or df["count"].sum() == 0:
        return _empty("No classified events yet")
    fig = go.Figure(go.Pie(labels=df["classification"].str.replace("_", " ").str.title(), values=df["count"],
                           hole=0.55, marker={"colors": PALETTE}, textinfo="percent"))
    fig.update_layout(height=340, margin={"l": 10, "r": 10, "t": 10, "b": 10}, legend={"font": {"size": 12}})
    return fig


def site_chart(df: pd.DataFrame) -> go.Figure:
    if df.empty:
        return _empty("No site data")
    fig = go.Figure(go.Bar(x=df["alerts"], y=df["site"], orientation="h", marker_color=TEAL, text=df["alerts"],
                           textposition="auto"))
    fig.update_layout(height=220, margin={"l": 10, "r": 10, "t": 10, "b": 10}, xaxis_title="Alerts")
    return fig


def heartbeat_chart(frame: pd.DataFrame, alert_at, names: dict[str, str]) -> go.Figure:
    """One row per device; each dot is a heartbeat. Gaps and silence are visible at a glance."""
    if frame.empty:
        return _empty("No telemetry in this window")
    fig = go.Figure()
    for idx, asset_id in enumerate(sorted(frame["asset_id"].unique())):
        part = frame[frame["asset_id"] == asset_id]
        fig.add_trace(go.Scatter(x=part["timestamp"], y=[names.get(asset_id, asset_id)] * len(part), mode="markers",
                                 marker={"size": 6, "color": PALETTE[idx % len(PALETTE)], "symbol": "line-ns-open"},
                                 name=asset_id, hovertemplate="%{x|%H:%M:%S} UTC<br>RSSI %{customdata} dBm",
                                 customdata=part["rssi_dbm"]))
    fig.add_vline(x=alert_at, line={"color": RED, "dash": "dash"})
    fig.add_annotation(x=alert_at, y=1.06, yref="paper", text="Alert raised", showarrow=False, font={"color": RED})
    fig.update_layout(height=320, margin={"l": 10, "r": 10, "t": 30, "b": 10}, showlegend=False,
                      xaxis_title="Time (UTC, synthetic)")
    return fig


def rssi_chart(frame: pd.DataFrame, names: dict[str, str]) -> go.Figure:
    if frame.empty:
        return _empty("No telemetry in this window")
    fig = go.Figure()
    for idx, asset_id in enumerate(sorted(frame["asset_id"].unique())):
        part = frame[frame["asset_id"] == asset_id]
        fig.add_trace(go.Scatter(x=part["timestamp"], y=part["rssi_dbm"], mode="lines", name=names.get(asset_id, asset_id),
                                 line={"color": PALETTE[idx % len(PALETTE)], "width": 2}))
    fig.add_hrect(y0=-120, y1=-100, fillcolor=AMBER, opacity=0.12, line_width=0)
    fig.update_layout(height=300, margin={"l": 10, "r": 10, "t": 10, "b": 10}, yaxis_title="Signal (dBm)",
                      legend={"orientation": "h", "y": -0.25})
    return fig


# Public reference points (capital-city centres and approximate state label positions) for map context only.
AU_CITIES: tuple[tuple[str, float, float], ...] = (
    ("Sydney", -33.8688, 151.2093), ("Melbourne", -37.8136, 144.9631), ("Brisbane", -27.4698, 153.0251),
    ("Perth", -31.9523, 115.8613), ("Adelaide", -34.9285, 138.6007), ("Hobart", -42.8821, 147.3272),
    ("Darwin", -12.4634, 130.8456), ("Canberra", -35.2809, 149.1300),
)
AU_STATE_LABELS: tuple[tuple[str, float, float], ...] = (
    ("WA", -25.5, 121.5), ("NT", -19.5, 133.4), ("SA", -30.0, 135.6), ("QLD", -22.5, 144.5),
    ("NSW", -32.2, 146.8), ("VIC", -36.4, 142.2), ("TAS", -42.0, 146.6),
)
STATUS_COLOURS = {"Normal": TEAL, "Open incident": AMBER, "Needs decision": RED}


def australia_map(sites: pd.DataFrame, view: str = "Australia", use_tiles: bool = True) -> go.Figure:
    """Sites as status-coloured markers sized by device count. Devices are shown at site level (no invented positions)."""
    if sites.empty:
        return _empty("No sites")
    trace = go.Scattermap if use_tiles else go.Scatter

    def xy(lat, lon) -> dict:
        return {"lat": list(lat), "lon": list(lon)} if use_tiles else {"x": list(lon), "y": list(lat)}

    fig = go.Figure()
    fig.add_trace(trace(**xy([c[1] for c in AU_CITIES], [c[2] for c in AU_CITIES]), mode="markers+text",
                        marker={"size": 6, "color": CHARCOAL}, text=[c[0] for c in AU_CITIES], textposition="top right",
                        name="Capital cities", hoverinfo="text"))
    if view == "Australia":
        fig.add_trace(trace(**xy([s[1] for s in AU_STATE_LABELS], [s[2] for s in AU_STATE_LABELS]), mode="text",
                            text=[s[0] for s in AU_STATE_LABELS], textfont={"size": 15, "color": "#7A8699"},
                            name="States", hoverinfo="skip"))
    for status, colour in STATUS_COLOURS.items():
        part = sites[sites["status"] == status]
        if part.empty:
            continue
        hover = [f"<b>{r.site}</b><br>{r.suburb} {r.state} {r.postcode}<br>{r.devices} connected devices"
                 f"<br>{r.devices_affected} affected · {r.open_incidents} open incident(s)"
                 f"<br>{r.awaiting_approval} awaiting approval<br>{r.alerts_30d} alerts in 30 days<br>{r.latest}"
                 for r in part.itertuples()]
        fig.add_trace(trace(**xy(part["latitude"], part["longitude"]), mode="markers+text",
                            marker={"size": [14 + 3 * d for d in part["devices"]], "color": colour, "opacity": 0.85},
                            text=[f"{r.site.split()[0]} · {r.devices}" for r in part.itertuples()],
                            textposition="bottom right", name=f"Site: {status}", hovertext=hover, hoverinfo="text"))
    centre, zoom = ({"lat": -27.5, "lon": 134.0}, 2.9) if view == "Australia" else ({"lat": -37.4, "lon": 144.3}, 6.6)
    fig.update_layout(height=520, margin={"l": 0, "r": 0, "t": 0, "b": 0}, legend={"orientation": "h", "y": -0.06})
    if use_tiles:
        fig.update_layout(map={"style": "open-street-map", "center": centre, "zoom": zoom})
    else:
        span = (112, 155, -44, -10) if view == "Australia" else (140.5, 148.5, -39.5, -34.5)
        fig.update_xaxes(title="Longitude", range=[span[0], span[1]])
        fig.update_yaxes(title="Latitude", range=[span[2], span[3]], scaleanchor="x", scaleratio=1)
    return fig
