"""Feature preparation helpers. Input values must share documented units."""
from ml.data_preprocessing import FEATURES

def validate_feature_frame(frame):
    missing = [name for name in FEATURES if name not in frame.columns]
    if missing:
        raise ValueError(f"Missing model features: {', '.join(missing)}")
    return frame.loc[:, FEATURES]
