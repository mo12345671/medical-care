from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from analysis.rules.config import load_config

from ..db.models import Alert, Analysis, Baby, BabyCaregiver, Device, PushToken, Reading, User
from ..schemas.api import (BabyIn, BabyOut, BabyPatch, CommandIn, DeviceIn, DeviceOut, DevicePatch, LoginIn, Page,
                           PushTokenIn, RegisterIn, TokenOut, UserOut, UserPatch)
from ..security import create_token, current_user, get_db, hash_password, require_baby_access, verify_password
from ..services.alerts import alert_dict
from ..services.ingest import analysis_dict, baby_context, reading_dict

router = APIRouter()
DISCLAIMER = {
    "en": "This app supports monitoring at home. It does not replace medical care or a certified medical device. "
          "If you are worried about your baby, contact your doctor or emergency services.",
    "ar": "هذا التطبيق يساعد في المراقبة المنزلية ولا يغني عن الرعاية الطبية أو جهاز طبي معتمد. "
          "إذا كنت قلقاً على طفلك، اتصل بطبيبك أو بالإسعاف.",
}


def _baby_out(b: Baby) -> BabyOut:
    ctx = baby_context(b)
    cfg = load_config()
    group, _ = cfg.select_group(ctx.age_days, ctx.gestational_age_weeks)
    out = BabyOut.model_validate(b)
    out.age_days, out.preterm, out.rule_group = ctx.age_days, ctx.gestational_age_weeks < cfg.preterm_below_weeks, group["id"]
    return out


def _range(start: Optional[datetime], end: Optional[datetime]) -> tuple[datetime, datetime]:
    end = end or datetime.now(timezone.utc)
    start = start or end - timedelta(hours=6)
    if start.tzinfo is None: start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None: end = end.replace(tzinfo=timezone.utc)
    if start > end:
        raise HTTPException(422, "start must be before end")
    return start, end


# ---- auth ----------------------------------------------------------------------------------
@router.post("/auth/register", response_model=TokenOut, status_code=201, tags=["auth"])
def register(body: RegisterIn, db: Session = Depends(get_db)) -> TokenOut:
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "email already registered")
    u = User(email=body.email.lower(), password_hash=hash_password(body.password), full_name=body.full_name,
             language=body.language)
    db.add(u); db.commit()
    return TokenOut(access_token=create_token(u.id))


@router.post("/auth/login", response_model=TokenOut, tags=["auth"])
def login(body: LoginIn, db: Session = Depends(get_db)) -> TokenOut:
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "wrong email or password")
    return TokenOut(access_token=create_token(u.id))


@router.get("/me", response_model=UserOut, tags=["auth"])
def me(user: User = Depends(current_user)) -> User:
    return user


@router.patch("/me", response_model=UserOut, tags=["auth"])
def patch_me(body: UserPatch, user: User = Depends(current_user), db: Session = Depends(get_db)) -> User:
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(user, k, v)
    db.merge(user); db.commit()
    return user


# ---- babies --------------------------------------------------------------------------------
@router.get("/babies", response_model=list[BabyOut], tags=["babies"])
def list_babies(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[BabyOut]:
    rows = db.scalars(select(Baby).join(BabyCaregiver).where(BabyCaregiver.user_id == user.id).order_by(Baby.id)).all()
    return [_baby_out(b) for b in rows]


@router.post("/babies", response_model=BabyOut, status_code=201, tags=["babies"])
def create_baby(body: BabyIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> BabyOut:
    b = Baby(**body.model_dump())
    db.add(b); db.flush()
    db.add(BabyCaregiver(baby_id=b.id, user_id=user.id, role="parent")); db.commit()
    return _baby_out(b)


@router.get("/babies/{baby_id}", response_model=BabyOut, tags=["babies"])
def get_baby(baby_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)) -> BabyOut:
    require_baby_access(db, user, baby_id)
    return _baby_out(db.get(Baby, baby_id))  # type: ignore[arg-type]


@router.patch("/babies/{baby_id}", response_model=BabyOut, tags=["babies"])
def patch_baby(baby_id: int, body: BabyPatch, user: User = Depends(current_user), db: Session = Depends(get_db)) -> BabyOut:
    require_baby_access(db, user, baby_id)
    b = db.get(Baby, baby_id)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(b, k, v)
    db.commit()
    return _baby_out(b)  # type: ignore[arg-type]


@router.get("/babies/{baby_id}/readings", response_model=Page, tags=["data"])
def readings(baby_id: int, start: Optional[datetime] = None, end: Optional[datetime] = None,
             limit: int = Query(2000, ge=1, le=20000), user: User = Depends(current_user),
             db: Session = Depends(get_db)) -> Page:
    require_baby_access(db, user, baby_id)
    s, e = _range(start, end)
    rows = db.scalars(select(Reading).where(Reading.baby_id == baby_id, Reading.ts >= s, Reading.ts <= e)
                      .order_by(Reading.ts.desc()).limit(limit)).all()
    items = [reading_dict(r) for r in reversed(rows)]
    return Page(items=items, count=len(items))


@router.get("/babies/{baby_id}/analyses", response_model=Page, tags=["data"])
def analyses(baby_id: int, start: Optional[datetime] = None, end: Optional[datetime] = None,
             severity: Optional[str] = None, limit: int = Query(500, ge=1, le=5000),
             user: User = Depends(current_user), db: Session = Depends(get_db)) -> Page:
    require_baby_access(db, user, baby_id)
    s, e = _range(start, end)
    q = select(Analysis).where(Analysis.baby_id == baby_id, Analysis.ts >= s, Analysis.ts <= e)
    if severity:
        q = q.where(Analysis.severity == severity)
    rows = db.scalars(q.order_by(Analysis.ts.desc()).limit(limit)).all()
    return Page(items=[analysis_dict(a) for a in rows], count=len(rows))


@router.get("/babies/{baby_id}/latest", tags=["data"])
def latest(baby_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    require_baby_access(db, user, baby_id)
    r = db.scalar(select(Reading).where(Reading.baby_id == baby_id).order_by(Reading.ts.desc()))
    a = db.scalar(select(Analysis).where(Analysis.baby_id == baby_id).order_by(Analysis.ts.desc()))
    devs = db.scalars(select(Device).where(Device.baby_id == baby_id)).all()
    return {"reading": reading_dict(r) if r else None, "analysis": analysis_dict(a) if a else None,
            "devices": [DeviceOut.model_validate(d).model_dump(mode="json") for d in devs]}


# ---- alerts --------------------------------------------------------------------------------
@router.get("/babies/{baby_id}/alerts", response_model=Page, tags=["alerts"])
def list_alerts(baby_id: int, state: Optional[str] = None, limit: int = Query(200, ge=1, le=2000),
                user: User = Depends(current_user), db: Session = Depends(get_db)) -> Page:
    require_baby_access(db, user, baby_id)
    q = select(Alert).where(Alert.baby_id == baby_id)
    if state:
        q = q.where(Alert.state.in_(state.split(",")))
    rows = db.scalars(q.order_by(Alert.created_at.desc()).limit(limit)).all()
    return Page(items=[alert_dict(a) for a in rows], count=len(rows))


def _alert_for(db: Session, user: User, alert_id: int) -> Alert:
    a = db.get(Alert, alert_id)
    if a is None or a.baby_id is None:
        raise HTTPException(404, "alert not found")
    require_baby_access(db, user, a.baby_id)
    return a


@router.post("/alerts/{alert_id}/acknowledge", tags=["alerts"])
async def ack(alert_id: int, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    a = await request.app.state.alerts.acknowledge(db, _alert_for(db, user, alert_id), user.id)
    return alert_dict(a)


@router.post("/alerts/{alert_id}/resolve", tags=["alerts"])
async def resolve(alert_id: int, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    a = await request.app.state.alerts.resolve(db, _alert_for(db, user, alert_id), user.id)
    return alert_dict(a)


# ---- devices -------------------------------------------------------------------------------
def _my_baby_ids(db: Session, user: User) -> list[int]:
    return list(db.scalars(select(BabyCaregiver.baby_id).where(BabyCaregiver.user_id == user.id)).all())


@router.get("/devices", response_model=list[DeviceOut], tags=["devices"])
def list_devices(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[Device]:
    return list(db.scalars(select(Device).where(Device.baby_id.in_(_my_baby_ids(db, user)))).all())


@router.post("/devices", response_model=DeviceOut, status_code=201, tags=["devices"])
def add_device(body: DeviceIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> Device:
    require_baby_access(db, user, body.baby_id)
    dev = db.get(Device, body.device_id)
    if dev and dev.baby_id and dev.baby_id not in _my_baby_ids(db, user):
        raise HTTPException(409, "device belongs to another account")
    if dev is None:
        dev = Device(id=body.device_id)
        db.add(dev)
    dev.baby_id, dev.label = body.baby_id, body.label or body.device_id
    db.commit()
    return dev


@router.patch("/devices/{device_id}", response_model=DeviceOut, tags=["devices"])
def patch_device(device_id: str, body: DevicePatch, user: User = Depends(current_user), db: Session = Depends(get_db)) -> Device:
    dev = db.get(Device, device_id)
    if dev is None or dev.baby_id not in _my_baby_ids(db, user):
        raise HTTPException(404, "device not found")
    if body.baby_id is not None:
        require_baby_access(db, user, body.baby_id)
        dev.baby_id = body.baby_id
    if body.label is not None:
        dev.label = body.label
    db.commit()
    return dev


@router.delete("/devices/{device_id}", status_code=204, tags=["devices"])
def unlink_device(device_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    dev = db.get(Device, device_id)
    if dev is None or dev.baby_id not in _my_baby_ids(db, user):
        raise HTTPException(404, "device not found")
    dev.baby_id = None
    db.commit()


@router.post("/devices/{device_id}/commands", tags=["devices"])
def command(device_id: str, body: CommandIn, request: Request, user: User = Depends(current_user),
            db: Session = Depends(get_db)) -> dict:
    dev = db.get(Device, device_id)
    if dev is None or dev.baby_id not in _my_baby_ids(db, user):
        raise HTTPException(404, "device not found")
    if body.cmd == "set_interval":
        if body.seconds is None:
            raise HTTPException(422, "seconds is required for set_interval")
        dev.interval_s = body.seconds
        db.commit()
    bridge = request.app.state.mqtt
    sent = bool(bridge and bridge.publish_command(device_id, body.model_dump(exclude_none=True)))
    return {"sent": sent}


# ---- push tokens ---------------------------------------------------------------------------
@router.post("/push-tokens", status_code=204, tags=["notifications"])
def register_push(body: PushTokenIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    existing = db.scalar(select(PushToken).where(PushToken.token == body.token))
    if existing:
        existing.user_id, existing.platform = user.id, body.platform
    else:
        db.add(PushToken(user_id=user.id, token=body.token, platform=body.platform))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()


@router.delete("/push-tokens", status_code=204, tags=["notifications"])
def unregister_push(body: PushTokenIn, user: User = Depends(current_user), db: Session = Depends(get_db)) -> None:
    t = db.scalar(select(PushToken).where(PushToken.token == body.token, PushToken.user_id == user.id))
    if t:
        db.delete(t); db.commit()


# ---- system --------------------------------------------------------------------------------
@router.get("/system/info", tags=["system"])
def system_info(request: Request) -> dict:
    cfg = load_config()
    st = request.app.state
    return {
        "thresholds_clinically_reviewed": cfg.all_reviewed,
        "thresholds_warning": None if cfg.all_reviewed else "Thresholds not clinically reviewed",
        "skin_temperature_note": cfg.skin_note,
        "ml_available": st.engine.model is not None,
        "ml_version": getattr(st.engine.model, "version", None),
        "llm_enabled": st.llm_enabled,
        "push_enabled": st.notifier.fcm.enabled,
        "mqtt_connected": bool(st.mqtt and st.mqtt.connected),
        "ingest": st.ingest.stats,
        "disclaimer": DISCLAIMER,
    }


@router.get("/health", tags=["system"])
def health() -> dict:
    return {"ok": True}
