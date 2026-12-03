"""FastAPI entry point. Run from backend/:  uvicorn app.main:app --reload"""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from analysis.engine import AnalysisEngine
from analysis.explain import llm
from analysis.ml.model import AnomalyModel
from notifications.fcm import FCMSender
from notifications.telegram import TelegramSender

from .api.routes import router as api_router
from .config import Settings, get_settings
from .db.session import Database
from .mqtt_client import MQTTBridge
from .security import get_db
from .seed import seed_demo
from .services.alerts import AlertManager
from .services.ingest import IngestService
from .services.monitor import run_loops
from .services.notifier import Notifier
from .ws.manager import ConnectionManager
from .ws.routes import router as ws_router

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(settings: Optional[Settings] = None, engine: Optional[AnalysisEngine] = None,
               start_background: bool = True) -> FastAPI:
    s = settings or get_settings()
    db = Database(s.database_url)
    db.create_all()
    if s.seed_demo:
        seed_demo(db, s.demo_password)
    ws = ConnectionManager()
    notifier = Notifier(FCMSender(s.firebase_credentials_path),
                        TelegramSender(s.telegram_enabled, s.telegram_bot_token, s.telegram_chat_id))
    alerts = AlertManager(s, notifier, ws)
    eng = engine or AnalysisEngine(model=AnomalyModel.load(s.ml_model_path))
    ingest = IngestService(db, s, eng, alerts, ws)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        stop = asyncio.Event()
        task = None
        if start_background:
            task = asyncio.create_task(run_loops(db, s, alerts, ws, stop))
            if s.mqtt_enabled:
                app.state.mqtt = MQTTBridge(s, ingest, asyncio.get_running_loop())
                app.state.mqtt.start()
        yield
        stop.set()
        if task:
            await task
        if app.state.mqtt:
            app.state.mqtt.stop()

    app = FastAPI(title="Neonatal Monitor API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.state.db, app.state.ws, app.state.notifier = db, ws, notifier
    app.state.alerts, app.state.engine, app.state.ingest = alerts, eng, ingest
    app.state.mqtt = None
    app.state.llm_enabled = llm.enabled()
    app.dependency_overrides[get_db] = db.dependency
    app.include_router(api_router)
    app.include_router(ws_router)
    return app


app = create_app()
