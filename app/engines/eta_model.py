import pickle
import os
import numpy as np
from datetime import datetime, timezone

# Load model once at import time — not on every request
MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "ml", "eta_model.pkl")

model = None

def load_model():
    global model
    try:
        with open(MODEL_PATH, "rb") as f:
            model = pickle.load(f)
        print("ETA model loaded successfully")
    except FileNotFoundError:
        print("WARNING: ETA model not found. Predictions will use fallback.")
        model = None


def predict_eta(distance_km, agent_speed_kmh=25.0, weight_kg=1.0, is_gated=0):
    """
    Predict delivery time in seconds.
    Falls back to naive distance/speed if model isn't loaded.
    """
    if model is None:
        # Fallback: naive estimate with traffic buffer
        return int((distance_km / agent_speed_kmh) * 3600 * 1.3)

    now = datetime.now(timezone.utc)

    features = np.array([[
        distance_km,
        now.hour,
        now.weekday(),
        weight_kg,
        is_gated,
        agent_speed_kmh
    ]])

    prediction = model.predict(features)[0]

    # Clamp to realistic range
    return int(np.clip(prediction, 120, 7200))


# Load on import
load_model()