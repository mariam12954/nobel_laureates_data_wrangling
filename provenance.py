"""Provenance helpers (M1). M2 and M3 call save_raw() for every download."""
import csv, hashlib, os, datetime as dt
import yaml

MANIFEST_COLS = ["file", "source_url", "retrieved_at_utc", "sha256", "rows", "notes"]

def cfg(path="config.yaml"):
    with open(path) as f:
        return yaml.safe_load(f)

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def save_raw(content, name, source_url, ext="json", rows="", notes="", config=None):
    """Write bytes to data/raw/<name>_<UTC timestamp>.<ext> (never overwrite) and append a MANIFEST row."""
    config = config or cfg()
    raw_dir, manifest = config["paths"]["raw"], config["paths"]["manifest"]
    os.makedirs(raw_dir, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    path = os.path.join(raw_dir, f"{name}_{now.strftime('%Y%m%dT%H%M%SZ')}.{ext}")
    if os.path.exists(path):
        raise FileExistsError(f"Raw is sacred, refusing to overwrite {path}")
    if isinstance(content, str):
        content = content.encode("utf-8")
    with open(path, "wb") as f:
        f.write(content)
    new = not os.path.exists(manifest)
    with open(manifest, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(MANIFEST_COLS)
        w.writerow([os.path.basename(path), source_url, now.isoformat(), sha256_file(path), rows, notes])
    return path

def read_manifest(config=None):
    import pandas as pd
    config = config or cfg()
    return pd.read_csv(config["paths"]["manifest"], dtype=str).fillna("")

def verify_raw(path, config=None):
    """Raise if the file's sha256 differs from the manifest. Called by every loader before reading."""
    config = config or cfg()
    m = read_manifest(config)
    row = m[m["file"] == os.path.basename(path)]
    if row.empty:
        raise ValueError(f"{path} is not in the manifest")
    actual, expected = sha256_file(path), row.iloc[0]["sha256"]
    if actual != expected:
        raise ValueError(f"HASH MISMATCH for {path}: manifest={expected} actual={actual}")
    return True

def verify_all(config=None):
    """Re-hash every raw file and compare with the manifest (defense: 'Raw is sacred')."""
    import pandas as pd
    config = config or cfg()
    m = read_manifest(config)
    out = []
    for _, r in m.iterrows():
        p = os.path.join(config["paths"]["raw"], r["file"])
        actual = sha256_file(p) if os.path.exists(p) else None
        out.append({"file": r["file"], "manifest_sha256": r["sha256"][:12] + "…",
                    "actual_sha256": (actual or "MISSING")[:12] + "…", "match": actual == r["sha256"]})
    return pd.DataFrame(out)
