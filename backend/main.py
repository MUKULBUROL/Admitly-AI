from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import socketio

from config.settings import get_settings
from routes import admitly, companions, rooms, webrtc, did, recordings
from websocket.signaling import sio
from app.db.store import get_store

settings = get_settings()
get_store(settings.sqlite_db_path).ensure_demo_profile()

app = FastAPI(title="Admitly AI — College Consultant API", version="2.0.0")

allowed_origins = [
    settings.frontend_url,
    "http://localhost:5173",
    "http://localhost:3000",
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(admitly.router)
app.include_router(companions.router, prefix="/api/companions", tags=["companions"])
app.include_router(rooms.router, prefix="/api/video/rooms", tags=["rooms"])
app.include_router(webrtc.router, prefix="/api/webrtc", tags=["webrtc"])
app.include_router(did.router)
app.include_router(recordings.router)

socket_app = socketio.ASGIApp(sio, app)


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "app": "Admitly AI",
        "llm_provider": settings.llm_provider,
        "groq_configured": settings.has_groq(),
    }


@app.get("/")
async def root():
    return {
        "message": "Admitly AI — AI College Consultant API",
        "version": "2.0.0",
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:socket_app", host="0.0.0.0", port=settings.port, reload=True)
