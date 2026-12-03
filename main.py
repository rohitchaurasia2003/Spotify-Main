from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from predictor import GB_WEIGHT, Predictor

state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["p"] = Predictor()   # models load once at startup
    yield
    state.clear()


app = FastAPI(title="Spotify Streams Predictor", version="1.0.0", lifespan=lifespan)


app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class SongIn(BaseModel):
    album_name: str = Field(..., min_length=1, examples=["ODDINARY"])
    album_type: Literal[
        "Mini Album", "Mixtape", "Promo Single", "Remix", "Repackage",
        "Single", "Soundtrack", "Studio Album", "Unknown",
    ] = Field(..., examples=["Mini Album"])
    release_year: int = Field(..., ge=1900, le=2100, examples=[2022])
    bpm: float = Field(..., gt=0, le=300, examples=[128])
    avg_percent_song_played: float = Field(..., ge=0, le=100, examples=[72.5])
    song_length_sec: float = Field(..., gt=0, examples=[185])

    model_config = {
        "str_strip_whitespace": True,
        "json_schema_extra": {"examples": [{
            "album_name": "ODDINARY", "album_type": "Mini Album", "release_year": 2022,
            "bpm": 128, "avg_percent_song_played": 72.5, "song_length_sec": 185}]},
    }


class PredictionOut(BaseModel):
    predicted_streams: float
    gb_prediction: float
    rf_prediction: float
    album_known: bool


@app.get("/health")
def health():
    return {"status": "ok", "gb_weight": GB_WEIGHT, "known_albums": len(state["p"].album_means)}


@app.get("/albums")
def albums():
    return sorted(state["p"].album_means)


@app.post("/predict", response_model=PredictionOut)
def predict(song: SongIn):
    return state["p"].predict([song.model_dump()])[0]


@app.post("/predict/batch", response_model=list[PredictionOut])
def predict_batch(songs: list[SongIn]):
    if not songs:
        raise HTTPException(400, "Empty list")
    if len(songs) > 1000:
        raise HTTPException(400, "Max 1000 songs per request")
    return state["p"].predict([s.model_dump() for s in songs])


FRONTEND_DIR = Path(__file__).parent


@app.get("/", include_in_schema=False)
def frontend():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/style.css", include_in_schema=False)
def stylesheet():
    return FileResponse(FRONTEND_DIR / "style.css", media_type="text/css")


@app.get("/script.js", include_in_schema=False)
def javascript():
    return FileResponse(FRONTEND_DIR / "script.js", media_type="text/javascript")