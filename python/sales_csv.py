"""Bound and preflight CSV uploads before materializing a pandas DataFrame."""

from __future__ import annotations

import csv
import io
from typing import BinaryIO

import pandas as pd


MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_IMPORT_ROWS = 100_000


def read_bounded_sales_csv(
    uploaded_file: BinaryIO,
    *,
    max_bytes: int = MAX_UPLOAD_BYTES,
    max_rows: int = MAX_IMPORT_ROWS,
) -> pd.DataFrame:
    """Read a CSV only after checking its byte size and logical data-row count.

    The row-count pass uses Python's CSV parser, so quoted fields containing
    embedded newlines are counted as one record. It runs before pandas builds
    a DataFrame, avoiding expensive materialization for over-limit uploads.
    The input stream is reset to position zero on both success and failure.
    """
    if max_bytes <= 0 or max_rows < 0:
        raise ValueError("Upload limits must be positive (row limit may be zero).")

    try:
        uploaded_file.seek(0)
        payload = uploaded_file.read(max_bytes + 1)
    except (AttributeError, OSError, ValueError) as error:
        raise ValueError("The uploaded CSV must be a readable, seekable file.") from error
    finally:
        try:
            uploaded_file.seek(0)
        except (AttributeError, OSError, ValueError):
            pass

    if not isinstance(payload, (bytes, bytearray)):
        raise TypeError("The uploaded CSV must be provided as a binary file.")
    if len(payload) > max_bytes:
        raise ValueError(f"CSV file exceeds the {max_bytes:,}-byte upload limit.")

    try:
        decoded = bytes(payload).decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("CSV must use UTF-8 encoding.") from error

    try:
        reader = csv.reader(io.StringIO(decoded, newline=""), strict=True)
        header = next(reader, None)
        if not header or not any(column.strip() for column in header):
            raise ValueError("CSV file is empty or has no header row.")

        row_count = 0
        for row in reader:
            # Match pandas' default skip_blank_lines behavior.
            if not row:
                continue
            row_count += 1
            if row_count > max_rows:
                raise ValueError(
                    f"CSV exceeds the {max_rows:,}-row import limit."
                )
    except csv.Error as error:
        raise ValueError(f"CSV structure is invalid: {error}") from error

    return pd.read_csv(io.BytesIO(payload))
