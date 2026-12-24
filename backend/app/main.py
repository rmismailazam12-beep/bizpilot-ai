"""Local-only Day 9 dual database, read-only assistant, auth and tenant-isolation teaching API."""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated,Literal
import os
import sqlite3
import psycopg
from .postgres import PostgresTarget,target_from_env
from fastapi import FastAPI,HTTPException,Request,Response,Depends
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel,ConfigDict,Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .database import initialize,record_sale,record_return,Conflict,Missing,transaction
from .reporting import dashboard,inventory
from .assistant import ask as assistant_ask,status as assistant_status
from .auth import authenticate,session_identity,revoke_session,SESSION_SECONDS,COOKIE_NAME

DEFAULT_DB=Path(__file__).resolve().parent.parent/"data"/"bizpilot_day7.sqlite3"
ORIGINS={f"http://{host}:{port}" for host in ("localhost","127.0.0.1") for port in (5173,8000,4173,8080)}

# Exact Host header names only: never add wildcard entries.
ALLOWED_HOSTS=["127.0.0.1","localhost","testserver",
               "backend.railway.internal","frontend.railway.internal"]

PUBLIC_ORIGIN = os.environ.get("BIZPILOT_PUBLIC_ORIGIN", "").strip()
if PUBLIC_ORIGIN:
    from urllib.parse import urlsplit
    parsed = urlsplit(PUBLIC_ORIGIN)
    if (parsed.scheme != "https" or not parsed.hostname or "*" in parsed.hostname
            or parsed.path or parsed.query or parsed.fragment
            or parsed.username or parsed.password):
        raise RuntimeError("A valid HTTPS origin is required.")
    if os.environ.get("BIZPILOT_DATABASE") != "postgresql":
        raise RuntimeError("Hosted demo requires PostgreSQL.")
    ORIGINS = {PUBLIC_ORIGIN}
    ALLOWED_HOSTS.append(parsed.hostname)


class LoginInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    email:str=Field(min_length=1,max_length=254)
    password:str=Field(min_length=1,max_length=256)

class AssistantInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    question:str=Field(min_length=1,max_length=500)
    days:Literal[7,30,90]=30
    mode:Literal["local","openai"]="local"

class SaleInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    product_id:str=Field(min_length=1,max_length=30)
    customer_id:Annotated[int,Field(strict=True,ge=1)]
    quantity:Annotated[int,Field(strict=True,ge=1,le=10000)]
    operation_key:str=Field(min_length=8,max_length=100,pattern=r"^[A-Za-z0-9_-]+$")

class ReturnInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    operation_key:str=Field(min_length=8,max_length=100,pattern=r"^[A-Za-z0-9_-]+$")

def create_app(db_path=None):
    if isinstance(db_path,PostgresTarget):
        path=db_path
    elif db_path is not None:
        path=Path(db_path)
    elif os.environ.get("BIZPILOT_DATABASE","sqlite")=="postgresql":
        path=target_from_env()
    elif os.environ.get("BIZPILOT_DATABASE","sqlite")=="sqlite":
        path=Path(os.environ.get("BIZPILOT_DB",DEFAULT_DB))
    else:
        raise RuntimeError("BIZPILOT_DATABASE must be sqlite or postgresql.")
    engine="postgresql" if isinstance(path,PostgresTarget) else "sqlite"
    @asynccontextmanager
    async def lifespan(app):
        initialize(path)
        yield
    app=FastAPI(title="BizPilot AI — Day 9 local API",version="0.5.0",lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=ALLOWED_HOSTS)

    @app.middleware("http")
    async def guard(request:Request,call_next):
        # Exact origin allowlist, including login/logout; do not trust request Host for this decision.
        if request.url.path.startswith("/api/") and request.method not in ("GET","HEAD","OPTIONS"):
            if request.headers.get("origin") not in ORIGINS:
                return JSONResponse(status_code=403,content={"detail":"Request origin not allowed."},headers={"Cache-Control":"no-store"})
        response=await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"]="no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(request:Request,exc:RequestValidationError):
        # Do not echo password values or submitted request bodies.
        return JSONResponse(status_code=422,content={"detail":"Invalid request fields."})
    @app.exception_handler(Conflict)
    async def conflict(request:Request,exc:Conflict):
        return JSONResponse(status_code=409,content={"detail":str(exc)})
    @app.exception_handler(Missing)
    async def missing(request:Request,exc:Missing):
        return JSONResponse(status_code=404,content={"detail":str(exc)})
    @app.exception_handler(psycopg.OperationalError)
    @app.exception_handler(psycopg.errors.LockNotAvailable)
    @app.exception_handler(psycopg.errors.QueryCanceled)
    @app.exception_handler(psycopg.errors.DeadlockDetected)
    @app.exception_handler(psycopg.errors.SerializationFailure)
    @app.exception_handler(sqlite3.OperationalError)
    async def unavailable(request:Request,exc:sqlite3.OperationalError):
        return JSONResponse(status_code=503,content={"detail":"Database temporarily unavailable. Retry mutations using their original operation key."})

    def current_user(request:Request):
        user=session_identity(path,request.cookies.get(COOKIE_NAME))
        if user is None:
            raise HTTPException(401,"Sign in to continue.")
        # Optional browser-side stale-tab guard. It never grants permission or selects a tenant.
        expected=request.headers.get("x-bizpilot-context")
        if expected is not None and expected!=f"{user['userId']}:{user['businessId']}":
            raise HTTPException(401,"Account changed in another tab. Sign in again.")
        return user
    def owner(user:dict=Depends(current_user)):
        if user["role"]!="owner":
            raise HTTPException(403,"Owner permission required.")
        return user

    @app.get("/api/health")
    def health():
        with transaction(path) as con:
            con.execute("SELECT 1").fetchone()
        return {"status":"ok","mode":"local-demo","database":engine}
    @app.post("/api/auth/login")
    def login(body:LoginInput,request:Request,response:Response):
        result=authenticate(path,body.email,body.password,request.cookies.get(COOKIE_NAME))
        if result is None:
            raise HTTPException(401,"Invalid credentials.")
        token,user=result
        # Local loopback HTTP only. Secure=True and HTTPS are required for a production system.
        response.set_cookie(COOKIE_NAME,token,max_age=SESSION_SECONDS,httponly=True,samesite="strict",secure=bool(PUBLIC_ORIGIN),path="/api")
        return user
    @app.get("/api/me")
    def me(user:dict=Depends(current_user)):
        return user
    @app.post("/api/auth/logout")
    def logout(request:Request,response:Response,user:dict=Depends(current_user)):
        revoke_session(path,request.cookies.get(COOKIE_NAME))
        response.delete_cookie(COOKIE_NAME,path="/api",httponly=True,samesite="strict",secure=bool(PUBLIC_ORIGIN))
        return {"status":"signed out"}
    @app.get("/api/inventory")
    def get_inventory(user:dict=Depends(current_user)):
        return inventory(path,user["businessId"])
    @app.get("/api/dashboard")
    def get_dashboard(days:int=30,user:dict=Depends(owner)):
        if days not in (7,30,90):
            raise HTTPException(422,"Use 7, 30 or 90 days.")
        return dashboard(path,user["businessId"],days)
    @app.get("/api/assistant/status")
    def assistant_config(user:dict=Depends(owner)):
        return assistant_status()
    @app.post("/api/assistant/ask")
    def assistant_report(body:AssistantInput,request:Request,user:dict=Depends(owner)):
        result=assistant_ask(path,user["businessId"],body.days,body.question,body.mode)
        if current_user(request)!=user:
            raise HTTPException(401,"Account changed. Sign in again.")
        return result
    @app.post("/api/demo/sales")
    def sale(body:SaleInput,user:dict=Depends(owner)):
        return record_sale(path,user["businessId"],body.operation_key,body.product_id,body.customer_id,body.quantity)
    @app.post("/api/demo/sales/{order_id}/return")
    def return_sale(order_id:str,body:ReturnInput,user:dict=Depends(owner)):
        return record_return(path,user["businessId"],body.operation_key,order_id)
    return app
app=create_app()
