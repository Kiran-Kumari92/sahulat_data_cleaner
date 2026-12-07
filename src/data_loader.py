"""Data loading + validation. Never modifies the original file."""
from pathlib import Path
import pandas as pd


class DataLoadError(Exception):
    """Raised with a user-friendly message when a CSV cannot be loaded."""


def load_csv(source) -> pd.DataFrame:
    """Load a CSV from a path or file-like object.
    Everything is read as text (dtype=str) so messy values such as '1500 PKR'
    are not silently coerced by pandas."""
    try:
        if isinstance(source, (str, Path)) and not Path(source).is_file():
            raise DataLoadError(f"File not found: {source}")
        df = pd.read_csv(source, dtype=str, keep_default_na=False)
    except DataLoadError:
        raise
    except pd.errors.EmptyDataError:
        raise DataLoadError("The CSV file is empty.")
    except UnicodeDecodeError:
        raise DataLoadError("Could not decode the file. Please save it as a UTF-8 CSV.")
    except pd.errors.ParserError as exc:
        raise DataLoadError(f"The file is not a valid CSV: {exc}")
    except Exception as exc:  # unexpected: surface it, never hide it
        raise DataLoadError(f"Unexpected error while reading CSV: {exc}")
    validate_dataframe(df)
    return df


def validate_dataframe(df: pd.DataFrame) -> None:
    if df is None or df.shape[1] == 0:
        raise DataLoadError("The file has no columns.")
    if len(df) == 0:
        raise DataLoadError("The file has headers but no data rows.")
