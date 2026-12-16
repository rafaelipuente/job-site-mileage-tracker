from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.routers import auth, stops, days, organizations, embed

settings = get_settings()

app = FastAPI(
    title="Job Site Mileage Tracker API",
    description="API for tracking job site stops and mileage",
    version="0.2.0",
)


class DynamicCORSMiddleware:
    """
    CORS middleware that supports both static origins and per-org allowed origins.
    """
    
    def __init__(self, app, static_origins: list[str]):
        self.app = app
        self.static_origins = set(static_origins)
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        headers = dict(scope.get("headers", []))
        origin = headers.get(b"origin", b"").decode()
        
        is_allowed = origin in self.static_origins
        
        if not is_allowed and origin:
            from app.database import SessionLocal
            from app.models import OrgAllowedOrigin
            db = SessionLocal()
            try:
                allowed = db.query(OrgAllowedOrigin).filter(
                    OrgAllowedOrigin.origin == origin
                ).first()
                is_allowed = allowed is not None
            finally:
                db.close()
        
        async def send_with_cors(message):
            if message["type"] == "http.response.start" and is_allowed:
                headers = list(message.get("headers", []))
                headers.append((b"access-control-allow-origin", origin.encode()))
                headers.append((b"access-control-allow-credentials", b"true"))
                headers.append((b"access-control-allow-methods", b"GET, POST, PUT, DELETE, OPTIONS"))
                headers.append((b"access-control-allow-headers", b"Authorization, Content-Type, X-Publishable-Key"))
                message = {**message, "headers": headers}
            await send(message)
        
        if scope["method"] == "OPTIONS" and is_allowed:
            await send_with_cors({
                "type": "http.response.start",
                "status": 200,
                "headers": [],
            })
            await send({"type": "http.response.body", "body": b""})
            return
        
        await self.app(scope, receive, send_with_cors)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/v1")
app.include_router(stops.router, prefix="/v1")
app.include_router(days.router, prefix="/v1")
app.include_router(organizations.router, prefix="/v1")
app.include_router(embed.router, prefix="/v1")


@app.get("/health")
async def health():
    return {"status": "ok"}
