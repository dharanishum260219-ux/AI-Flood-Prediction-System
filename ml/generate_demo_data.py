"""Create deterministic, entirely synthetic training rows using the stdlib."""
import csv
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "synthetic_demo.csv"
FIELDS = ["rainfall_24h_mm", "rainfall_72h_mm", "river_level_m", "river_level_change_m", "elevation_m", "slope_deg", "drainage_density", "flood_event"]

def generate(rows=1200, seed=17):
    rng = random.Random(seed)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        for _ in range(rows):
            rain24 = min(250, rng.gammavariate(1.7, 18))
            rain72 = min(500, rain24 + rng.gammavariate(2.1, 24))
            river = min(12, max(.2, rng.gauss(3.1, 1.25)))
            rise = min(3, max(-1.5, rng.gauss(.12, .5)))
            elevation = min(900, rng.gammavariate(2.4, 85))
            slope = min(40, rng.gammavariate(1.8, 3.2))
            drainage = min(12, rng.gammavariate(2, 1.1))
            score = rain24/75 + rain72/190 + river/7 + rise/1.2 + drainage/15 - elevation/1700 - slope/90 + rng.gauss(0,.24)
            writer.writerow({"rainfall_24h_mm": round(rain24,3), "rainfall_72h_mm": round(rain72,3), "river_level_m": round(river,3), "river_level_change_m": round(rise,3), "elevation_m": round(elevation,3), "slope_deg": round(slope,3), "drainage_density": round(drainage,3), "flood_event": int(score > 1.24)})
    print(f"Wrote {rows} synthetic rows to {OUT}")

if __name__ == "__main__":
    generate()
