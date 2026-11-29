"""FastAPI application shell, dashboard, and set builder routes."""

from __future__ import annotations

import logging
import re
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from chess_puzzles.data.repository import Database

logger = logging.getLogger(__name__)

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = Path.home() / ".chess_puzzles" / "puzzles.db"
FORM_DEFAULTS: dict[str, str | int] = {
    "name": "",
    "count": 10,
    "rating_min": "",
    "rating_max": "",
    "themes": "",
    "seed": 0,
    "mastery_target": 3,
}

_logging_configured = False


def _configure_logging() -> None:
    """Configure the root logger once, when the application starts."""
    global _logging_configured
    if _logging_configured:
        return
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logging.getLogger("chess_puzzles").setLevel(logging.INFO)
    _logging_configured = True


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open and initialize the local database for the application lifetime."""
    _configure_logging()
    database = Database(app.state.db_path)
    database.initialize()
    app.state.db = database
    logger.info("Web app ready with database at %s", database.db_path)
    try:
        yield
    finally:
        database.close()


def _required_int(form: Mapping[str, str], field: str) -> int:
    raw = (form.get(field) or "").strip()
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{field} must be an integer") from exc


def _optional_int(form: Mapping[str, str], field: str) -> int | None:
    raw = (form.get(field) or "").strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{field} must be an integer") from exc


def _form_values(body: bytes) -> dict[str, str]:
    """Parse a standard urlencoded form without extra dependencies."""
    parsed = parse_qs(body.decode("utf-8"), keep_blank_values=True)
    return {key: values[-1] for key, values in parsed.items()}


def _set_spec(form: Mapping[str, str]) -> dict:
    """Validate a submitted form and return a TrainingSet-shaped dict."""
    count = _required_int(form, "count")
    if count < 1:
        raise ValueError("count must be at least 1")
    mastery_target = _required_int(form, "mastery_target")
    if mastery_target < 1:
        raise ValueError("mastery target must be at least 1")
    seed = _required_int(form, "seed")
    rating_min = _optional_int(form, "rating_min")
    rating_max = _optional_int(form, "rating_max")
    if (
        rating_min is not None
        and rating_max is not None
        and rating_min > rating_max
    ):
        raise ValueError("rating minimum must not exceed rating maximum")

    themes = (
        token
        for token in re.split(r"[,\s]+", (form.get("themes") or "").strip())
        if token
    )
    return {
        "name": (form.get("name") or "").strip() or "Untitled set",
        "rating_min": rating_min,
        "rating_max": rating_max,
        "themes_any": list(dict.fromkeys(themes)),
        "count": count,
        "seed": seed,
        "mastery_target": mastery_target,
    }


def create_app(db_path: Path | None = None) -> FastAPI:
    """Build the FastAPI app; the database is initialized at startup."""
    app = FastAPI(title="Chess Puzzles", lifespan=lifespan)
    app.state.db_path = Path(db_path) if db_path is not None else DEFAULT_DB_PATH

    templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")
    app.mount(
        "/static",
        StaticFiles(directory=PACKAGE_DIR / "static"),
        name="static",
    )

    def database(request: Request) -> Database:
        return request.app.state.db

    def render(
        request: Request,
        name: str,
        context: dict,
        status_code: int = 200,
    ) -> Response:
        return templates.TemplateResponse(
            request=request,
            name=name,
            context=context,
            status_code=status_code,
        )

    # Database connections are opened in the lifespan thread, so routes are
    # async to keep every repository call on that same thread.
    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/", response_class=HTMLResponse)
    async def dashboard(request: Request) -> Response:
        sets = database(request).list_sets()
        return render(
            request,
            "dashboard.html",
            {"set_count": len(sets), "latest_sets": sets[:3]},
        )

    @app.get("/sets/new", response_class=HTMLResponse)
    async def new_set_form(request: Request) -> Response:
        return render(
            request,
            "set_form.html",
            {"error": None, "values": FORM_DEFAULTS, "defaults": FORM_DEFAULTS},
        )

    @app.post("/sets/new")
    async def create_set(request: Request) -> Response:
        form = _form_values(await request.body())
        try:
            spec = _set_spec(form)
        except ValueError as exc:
            return render(
                request,
                "set_form.html",
                {
                    "error": str(exc),
                    "values": form,
                    "defaults": FORM_DEFAULTS,
                },
                status_code=400,
            )
        saved = database(request).save_set(spec)
        logger.info("Created set %s (%s)", saved["set_id"], saved["name"])
        return RedirectResponse(
            url=request.url_for("set_detail", set_id=saved["set_id"]),
            status_code=303,
        )

    @app.get("/sets", response_class=HTMLResponse)
    async def list_sets(request: Request) -> Response:
        db = database(request)
        entries = []
        for training_set in db.list_sets():
            progress = db.get_progress(training_set["set_id"])
            entries.append(
                {
                    "spec": training_set,
                    "graduated": sum(1 for item in progress if item["graduated"]),
                    "progressed": len(progress),
                }
            )
        return render(request, "set_list.html", {"entries": entries})

    @app.get("/sets/{set_id}", response_class=HTMLResponse)
    async def set_detail(request: Request, set_id: int) -> Response:
        db = database(request)
        training_set = db.get_set(set_id)
        if training_set is None:
            raise HTTPException(status_code=404, detail="Set not found")
        progress = db.get_progress(set_id)
        return render(
            request,
            "set_detail.html",
            {
                "training_set": training_set,
                "progress": progress,
                "graduated_count": sum(1 for item in progress if item["graduated"]),
            },
        )

    return app
