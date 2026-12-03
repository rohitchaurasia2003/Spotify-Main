"""Core prediction logic (no FastAPI dependency, so it is easy to test)."""
import sys
import warnings
from pathlib import Path

import joblib
import pandas as pd

MODEL_DIR = Path(__file__).parent / "models"

# ---- Fallback for sklearn version mismatch -------------------------------
# GB model was pickled with sklearn 1.6.1 and refers to a top-level `_loss`
# module. Best fix: `pip install scikit-learn==1.6.1`. This shim is a fallback.
try:
    import _loss  # noqa: F401
except ModuleNotFoundError:
    import sklearn._loss._loss as _l
    sys.modules["_loss"] = _l

warnings.filterwarnings("ignore", message=".*InconsistentVersionWarning.*")

# ---- Config you may need to adjust ---------------------------------------
# Weight of the GB model in the blend (RF gets 1 - GB_WEIGHT).
GB_WEIGHT = 0.5
# bpm thresholds for tempo_category. "Fast" is the dropped baseline column.
SLOW_MAX_BPM = 100      # bpm <  100  -> Slow
MEDIUM_MAX_BPM = 130    # 100 <= bpm < 130 -> Medium, else Fast

ALBUM_TYPES = [
    "Mini Album", "Mixtape", "Promo Single", "Remix", "Repackage",
    "Single", "Soundtrack", "Studio Album", "Unknown",
]


class Predictor:
    def __init__(self):
        self.gb = joblib.load(MODEL_DIR / "spotify_gb_blend_model.joblib")
        self.rf = joblib.load(MODEL_DIR / "spotify_rf_blend_model.joblib")
        assets = joblib.load(MODEL_DIR / "spotify_target_encoding_assets.joblib")
        self.album_means: dict = assets["album_mean_streams"]
        self.global_mean = float(assets["global_mean"])
        self.columns = list(self.rf.feature_names_in_)

    def _row(self, d: dict) -> dict:
        enc = self.album_means.get(d["album_name"], self.global_mean)
        bpm = d["bpm"]
        row = {c: 0 for c in self.columns}
        row.update({
            "release_year": d["release_year"],
            "bpm": bpm,
            "avg_percent_song_played": d["avg_percent_song_played"],
            "song_length_sec": d["song_length_sec"],
            "album_target_encoded": enc,
            "album_retention_interaction": enc * d["avg_percent_song_played"],
        })
        at = f"album_type_{d['album_type']}"
        if at in row:
            row[at] = 1
        if bpm < SLOW_MAX_BPM:
            row["tempo_category_Slow"] = 1
        elif bpm < MEDIUM_MAX_BPM:
            row["tempo_category_Medium"] = 1
        return row

    def predict(self, items: list[dict]) -> list[dict]:
        X = pd.DataFrame([self._row(i) for i in items], columns=self.columns)
        gb = self.gb.predict(X)
        rf = self.rf.predict(X)
        blend = GB_WEIGHT * gb + (1 - GB_WEIGHT) * rf
        gb = [max(0.0, float(value)) for value in gb]
        rf = [max(0.0, float(value)) for value in rf]
        blend = [max(0.0, float(value)) for value in blend]
        return [
            {
                "predicted_streams": float(b),
                "gb_prediction": float(g),
                "rf_prediction": float(r),
                "album_known": i["album_name"] in self.album_means,
            }
            for i, b, g, r in zip(items, blend, gb, rf)
        ]
