from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select

from .config import Settings
from .db import init_db, make_engine
from .models import IntentRow
from .routers import intents, misc
from .seed import scenarios
from .workflow.machine import InvalidTransition
from .workflow.service import NotFound


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = make_engine(settings.database_url)
        app.state.sessionmaker = init_db(engine)
        Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
        if settings.seed_on_startup:
            with app.state.sessionmaker() as db:
                if not db.scalar(select(func.count()).select_from(IntentRow)):
                    scenarios.seed(db, settings)
        yield
        engine.dispose()

    app = FastAPI(title='IntentOS ProofLoop API', version='2.0.0', lifespan=lifespan)
    app.state.settings = settings
    app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_methods=['*'], allow_headers=['*'])

    @app.exception_handler(InvalidTransition)
    async def invalid_transition(_: Request, exc: InvalidTransition):
        return JSONResponse(status_code=409, content={'detail': str(exc), 'state': exc.state.value, 'action': exc.action})

    @app.exception_handler(NotFound)
    async def not_found(_: Request, __: NotFound):
        return JSONResponse(status_code=404, content={'detail': 'Intention not found'})

    app.include_router(misc.router)
    app.include_router(misc.demo)
    app.include_router(intents.router)
    if settings.static_dir and Path(settings.static_dir, 'index.html').is_file():
        _serve_web_app(app, Path(settings.static_dir))
    return app


def _serve_web_app(app: FastAPI, root: Path) -> None:
    """Serve the built React app, falling back to index.html for client-side routes."""
    root = root.resolve()
    if (root / 'assets').is_dir():
        app.mount('/assets', StaticFiles(directory=root / 'assets'), name='assets')

    @app.get('/{path:path}', include_in_schema=False)
    async def web_app(path: str):
        if path == 'api' or path.startswith('api/'):
            return JSONResponse(status_code=404, content={'detail': 'Not found'})
        file = (root / path).resolve()
        if path and file.is_file() and file.is_relative_to(root):
            return FileResponse(file)
        return FileResponse(root / 'index.html')


app = create_app()
