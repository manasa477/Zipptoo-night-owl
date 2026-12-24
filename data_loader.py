"""Auto-discovers and loads Zippto Night Owl raw data files."""
from pathlib import Path
from typing import Dict, Optional
import pandas as pd


RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def _read_file(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, low_memory=False)
    if path.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    raise ValueError(f"Unsupported file format: {path}")


def discover_raw_tables(raw_dir: Path = RAW_DIR) -> Dict[str, pd.DataFrame]:
    """Load all CSV/XLSX/Parquet files in data/raw/ keyed by lowercase stem."""
    if not raw_dir.exists():
        raise FileNotFoundError(
            f"Raw data directory not found: {raw_dir}. "
            "Extract zippto_night_owl_v1_1.zip into data/raw/ first."
        )

    files = sorted(
        p for p in raw_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in {".csv", ".xlsx", ".xls", ".parquet"}
    )
    if not files:
        raise FileNotFoundError(
            f"No data files found in {raw_dir}. "
            "Extract zippto_night_owl_v1_1.zip into data/raw/ first."
        )

    tables: Dict[str, pd.DataFrame] = {}
    for path in files:
        key = path.stem.lower().replace(" ", "_").replace("-", "_")
        if path.suffix.lower() in {".xlsx", ".xls"}:
            xl = pd.ExcelFile(path)
            if len(xl.sheet_names) > 1:
                for sheet in xl.sheet_names:
                    s_key = f"{key}__{sheet.lower().replace(' ', '_')}"
                    tables[s_key] = pd.read_excel(xl, sheet_name=sheet)
            else:
                tables[key] = _read_file(path)
        else:
            tables[key] = _read_file(path)

    return tables


def pick_table(tables: Dict[str, pd.DataFrame], keywords: tuple[str, ...]) -> Optional[pd.DataFrame]:
    """Find the first table whose key matches any keyword."""
    for kw in keywords:
        for k, df in tables.items():
            if kw in k:
                return df.copy()
    return None


def find_col(df: pd.DataFrame, candidates: tuple[str, ...]) -> Optional[str]:
    """Case-insensitive column resolver with substring fallback."""
    lower_map = {c.lower().strip(): c for c in df.columns}
    for cand in candidates:
        if cand.lower() in lower_map:
            return lower_map[cand.lower()]
    for cand in candidates:
        for lc, orig in lower_map.items():
            if cand.lower() in lc:
                return orig
    return None


def print_schema_summary(tables: Dict[str, pd.DataFrame]) -> None:
    print("\n=== DISCOVERED RAW TABLES ===")
    for name, df in tables.items():
        print(f"- {name}: {df.shape[0]:,} rows x {df.shape[1]} cols -> {list(df.columns)}")
    print("=============================\n")
