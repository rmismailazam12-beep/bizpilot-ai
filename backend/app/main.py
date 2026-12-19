"""Local-only instructional API. Do not deploy with public access."""
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated
import os
import sqlite3
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from .database import initialize, record_sale, record_return, Conflict, Missing
from .reporting import dashboard

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "bizpilot.sqlite3"

class SaleInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: str = Field(min_length=1,max_length=30)
    customer_id: Annotated[int, Field(strict=True,ge=1)]
    quantity: Annotated[int, Field(strict=True,ge=1,le=10000)]
    operation_key: str = Field(min_length=8,max_length=100,pattern=r"^[A-Za-z0-9_-]+$")

class ReturnInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_key: str = Field(min_length=8,max_length=100,pattern=r"^[A-Za-z0-9_-]+$")

def create_app(db_path=None):
    path = Path(db_path or os.environ.get("BIZPILOT_DB", DEFAULT_DB))

    @asynccontextmanager
    async def lifespan(app):
        initialize(path)
        yield

    app = FastAPI(title="BizPilot AI — local demo API",version="0.2.0",lifespan=lifespan)

    @app.exception_handler(Conflict)
    async def conflict(request:Request, exc:Conflict):
        return JSONResponse(status_code=409,content={"detail":str(exc)})

    @app.exception_handler(Missing)
    async def missing(request:Request, exc:Missing):
        return JSONResponse(status_code=404,content={"detail":str(exc)})

    @app.exception_handler(sqlite3.OperationalError)
    async def unavailable(request:Request, exc:sqlite3.OperationalError):
        return JSONResponse(status_code=503,content={"detail":"Database temporarily unavailable. Retry with the same operation key."})

    @app.get("/api/health")
    def health():
        return {"status":"ok","mode":"local-demo"}

    @app.get("/api/dashboard")
    def get_dashboard(days:int=30):
        if days not in (7,30,90):
            raise HTTPException(status_code=422,detail="Use 7, 30 or 90 days.")
        return dashboard(path,days)

    @app.post("/api/demo/sales")
    def sale(body:SaleInput):
        return record_sale(path,body.operation_key,body.product_id,body.customer_id,body.quantity)

    @app.post("/api/demo/sales/{order_id}/return")
    def return_sale(order_id:str,body:ReturnInput):
        return record_return(path,body.operation_key,order_id)

    return app

app = create_app()
