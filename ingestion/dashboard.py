import plotly.express as px
import plotly.io as pio
from dash import Dash, Input, Output, dcc, html
from flask import abort, g, request
from sqlalchemy import select

import analytics
from auth import authenticate
from db import engine, regions


pio.templates["board"] = pio.templates["plotly_white"]
pio.templates["board"].layout.update(
    colorway=["#0e7c66"], font={"family": "Schibsted Grotesk, system-ui", "color": "#12302c"},
    margin={"l": 60, "r": 20, "t": 50, "b": 40})
pio.templates.default = "board"

PAGE = """<!DOCTYPE html><html><head>{%metas%}<title>Analytics</title>{%css%}
<link href="https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@400;600&display=swap" rel="stylesheet">
<style>body{margin:0;font-family:'Schibsted Grotesk',system-ui;background:#f3f6f5}
.dash-graph{background:#fff;border:1px solid #dce6e3;border-radius:12px;margin-top:16px;padding:8px}</style>
</head><body>{%app_entry%}<footer>{%config%}{%scripts%}{%renderer%}</footer></body></html>"""


def allowed_region(user, requested):
    """Never trust the browser: an analyst always gets their own region."""
    return user.region_id if user.role == "analyst" else requested


def layout():
    with engine.connect() as conn:
        query = select(regions.c.id, regions.c.name).order_by(regions.c.name)
        if g.user.role == "analyst":
            query = query.where(regions.c.id == g.user.region_id)
        options = [{"label": r.name, "value": r.id} for r in conn.execute(query)]
    return html.Div(style={"fontFamily": "system-ui"}, children=[
        html.Div(style={"display": "flex", "gap": "12px", "flexWrap": "wrap"}, children=[
            dcc.DatePickerRange(id="dates", clearable=True, display_format="YYYY-MM-DD"),
            dcc.Dropdown(id="region", options=options, placeholder="All regions",
                         style={"width": "220px"}),
        ]),
        dcc.Loading([dcc.Graph(id=name) for name in ("trend", "by-region", "products")]),
    ])


def create_dashboard(server):
    @server.before_request
    def protect_dashboard():
        if request.path.startswith("/dash"):
            g.user = authenticate(request.cookies.get("access_token", ""))
            if not g.user:
                abort(401, "Please sign in again")

    app = Dash(__name__, server=server, url_base_pathname="/dash/")

    def serve_layout():
        # Dash also calls this to validate ids, with no signed-in user.
        from flask import has_request_context
        return layout() if has_request_context() and getattr(g, "user", None) else html.Div(
            [dcc.DatePickerRange(id="dates"), dcc.Dropdown(id="region")]
            + [dcc.Graph(id=name) for name in ("trend", "by-region", "products")])

    app.index_string = PAGE
    app.layout = serve_layout

    @app.callback(
        Output("trend", "figure"), Output("by-region", "figure"), Output("products", "figure"),
        Input("dates", "start_date"), Input("dates", "end_date"), Input("region", "value"))
    def update(start, end, region):
        args = (allowed_region(g.user, region), start, end)
        trend = analytics.query(analytics.TREND, *args)
        by_region = analytics.query(analytics.REGIONS, *args)
        products = analytics.query(analytics.PRODUCTS, *args)
        return (
            px.line(trend, x="month", y="revenue", hover_data=["growth"], markers=True,
                    title="Monthly revenue (growth % on hover)"),
            px.bar(by_region, x="region", y="revenue", hover_data=["share"],
                   title="Revenue by region"),
            px.bar(products.iloc[::-1], x="revenue", y="product", orientation="h",
                   title="Top 10 products"),
        )

    return app
