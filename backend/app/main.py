from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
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
    return app


app = create_app()
