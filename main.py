import json
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import DateTime, Integer, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./control_aseo.db")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

APP_PASSWORD = os.getenv("APP_PASSWORD", "cambiar-esta-clave")
SECRET_KEY = os.getenv("SECRET_KEY", "clave-local-solo-desarrollo")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class AppState(Base):
    __tablename__ = "app_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    data: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


Base.metadata.create_all(engine)

app = FastAPI(title="Control Productos Aseo Ecobus")
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY, same_site="lax", https_only=False)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def require_login(request: Request):
    if not request.session.get("authenticated"):
        raise HTTPException(status_code=401, detail="Sesión no iniciada")


LOGIN_HTML = """
<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Ingreso | Control de Aseo</title>
<style>
*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#f4f6f8;font-family:Arial,sans-serif;color:#1f2937}.box{width:min(420px,92vw);background:white;border:1px solid #e5e7eb;border-radius:16px;padding:28px;box-shadow:0 10px 30px rgba(0,0,0,.08)}h1{font-size:23px;margin:0 0 6px;color:#0f6b3a}p{color:#6b7280;margin:0 0 20px}label{display:block;font-weight:700;font-size:13px;margin-bottom:7px}input{width:100%;padding:12px;border:1px solid #d1d5db;border-radius:10px;font-size:16px}button{width:100%;margin-top:14px;padding:12px;border:0;border-radius:10px;background:#0f6b3a;color:white;font-weight:800;cursor:pointer}.error{background:#fee2e2;color:#991b1b;border-radius:9px;padding:10px;margin-bottom:14px}
</style>
</head>
<body><form class="box" method="post" action="/login"><h1>Control de Productos</h1><p>Aseo y mantención Ecobus</p>{error}<label>Contraseña</label><input type="password" name="password" required autofocus><button>Ingresar</button></form></body>
</html>
"""


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if request.session.get("authenticated"):
        return RedirectResponse("/", status_code=303)
    return LOGIN_HTML.replace("{error}", "")


@app.post("/login", response_class=HTMLResponse)
def login(request: Request, password: str = Form(...)):
    if password != APP_PASSWORD:
        return LOGIN_HTML.replace("{error}", '<div class="error">Contraseña incorrecta.</div>')
    request.session["authenticated"] = True
    return RedirectResponse("/", status_code=303)


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


@app.get("/")
def home(request: Request):
    if not request.session.get("authenticated"):
        return RedirectResponse("/login", status_code=303)
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/state", dependencies=[Depends(require_login)])
def read_state(db: Session = Depends(get_db)):
    row = db.get(AppState, 1)
    if row is None:
        return None
    try:
        return json.loads(row.data)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=500, detail="La información guardada está dañada") from exc


@app.put("/api/state", dependencies=[Depends(require_login)])
def save_state(payload: dict, db: Session = Depends(get_db)):
    required = ("productos", "conductores", "movimientos")
    if any(not isinstance(payload.get(key), list) for key in required):
        raise HTTPException(status_code=422, detail="Formato de datos inválido")

    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    row = db.get(AppState, 1)
    if row is None:
        row = AppState(id=1, data=serialized)
        db.add(row)
    else:
        row.data = serialized
        row.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True, "updated_at": row.updated_at.isoformat() if row.updated_at else None}


@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(select(1))
    database = "postgresql" if DATABASE_URL.startswith("postgresql") else "sqlite"
    return {"status": "ok", "database": database}
