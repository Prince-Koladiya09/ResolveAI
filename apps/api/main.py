from contextlib import asynccontextmanager

from fastapi import FastAPI, Response

from resolveai.config import Settings
from resolveai.db import available, connect

from .auth import router
from .errors import install_errors
from .knowledge import router as knowledge
from .reviews import router as reviews
from .runs import router as runs
from .tickets import router as tickets


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = connect(settings)

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(title="ResolveAI", lifespan=lifespan)
    app.state.engine = engine
    app.state.settings = settings
    install_errors(app)
    app.include_router(router)
    app.include_router(tickets)
    app.include_router(reviews)
    app.include_router(runs)
    app.include_router(knowledge)

    @app.get("/health/live")
    def live():
        return {"status": "alive"}

    @app.get("/health/ready")
    def ready(response: Response):
        if not available(engine):
            response.status_code = 503
            return {"status": "unavailable"}
        return {"status": "ready"}

    return app
