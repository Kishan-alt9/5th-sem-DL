from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
MODELS = ROOT / "models"
GRAPHS = ROOT / "results" / "graphs"
METRICS = ROOT / "results" / "metrics"
DOMAINS = ROOT / "config" / "brand_domains.json"
