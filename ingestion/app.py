import csv
import io
from functools import wraps

from flask import Flask, Response, abort, g, jsonify, request
from sqlalchemy import insert, select

import config
from auth import authenticate
from csvsafe import safe_cell
from dashboard import create_dashboard
from db import engine, upload_errors, uploads


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        # Header only, never the cookie, so another site cannot forge an upload (CSRF).
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme != "Bearer":
            abort(401)
        user = authenticate(token)
        if not user:
            abort(401)
        if user.role not in ("admin", "analyst"):
            abort(403)
        g.user = user
        return view(*args, **kwargs)
    return wrapper


def find_upload(conn, upload_id):
    query = select(uploads).where(uploads.c.id == upload_id)
    if g.user.role != "admin":
        query = query.where(uploads.c.user_id == g.user.id)
    row = conn.execute(query).first()
    if not row:
        abort(404)
    return dict(row._mapping)


def create_app():
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_BYTES

    @app.errorhandler(400)
    @app.errorhandler(401)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def as_json(error):
        return jsonify(detail=error.description), error.code

    @app.post("/ingest/uploads")
    @login_required
    def create_upload():
        file = request.files.get("file")
        if not file or not file.filename.lower().endswith(".csv"):
            abort(400, "Send a .csv file in the 'file' field")
        config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        with engine.begin() as conn:
            upload_id = conn.scalar(insert(uploads).values(
                user_id=g.user.id, filename=file.filename[-255:]).returning(uploads.c.id))
            # Saved before commit, under our own name, so the worker always finds it.
            file.save(config.UPLOAD_DIR / f"{upload_id}.csv")
        return jsonify(id=upload_id, status="pending"), 202

    @app.get("/ingest/uploads")
    @login_required
    def list_uploads():
        query = select(uploads).order_by(uploads.c.id.desc()).limit(50)
        if g.user.role != "admin":
            query = query.where(uploads.c.user_id == g.user.id)
        with engine.connect() as conn:
            return jsonify([dict(r._mapping) for r in conn.execute(query)])

    @app.get("/ingest/uploads/<int:upload_id>")
    @login_required
    def get_upload(upload_id):
        with engine.connect() as conn:
            return jsonify(find_upload(conn, upload_id))

    @app.get("/ingest/uploads/<int:upload_id>/errors.csv")
    @login_required
    def error_report(upload_id):
        with engine.connect() as conn:
            find_upload(conn, upload_id)
            rows = conn.execute(select(upload_errors.c.row_number, upload_errors.c.reason)
                                .where(upload_errors.c.upload_id == upload_id)
                                .order_by(upload_errors.c.row_number)).all()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(["row_number", "reason"])
        writer.writerows([safe_cell(c) for c in row] for row in rows)
        return Response(out.getvalue(), mimetype="text/csv", headers={
            "Content-Disposition": f"attachment; filename=upload-{upload_id}-errors.csv"})

    create_dashboard(app)
    return app


app = create_app()
