import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "python"))

from sales_csv import read_bounded_sales_csv


class BoundedSalesCsvTests(unittest.TestCase):
    def test_counts_logical_records_with_embedded_newlines(self):
        upload = io.BytesIO(
            b'Order_ID,Customer\n1,"A customer\nwith a line break"\n2,Another\n'
        )
        result = read_bounded_sales_csv(upload, max_rows=2)
        self.assertEqual(len(result), 2)
        self.assertEqual(
            result.loc[0, "Customer"], "A customer\nwith a line break"
        )
        self.assertEqual(upload.tell(), 0)

    def test_rejects_too_many_rows_before_pandas_materializes_dataframe(self):
        upload = io.BytesIO(b"Order_ID\n1\n2\n3\n")
        with patch("sales_csv.pd.read_csv") as read_csv:
            with self.assertRaisesRegex(ValueError, "2-row import limit"):
                read_bounded_sales_csv(upload, max_rows=2)
            read_csv.assert_not_called()
        self.assertEqual(upload.tell(), 0)

    def test_rejects_oversized_file_before_pandas_parsing(self):
        upload = io.BytesIO(b"Order_ID\n12345\n")
        with patch("sales_csv.pd.read_csv") as read_csv:
            with self.assertRaisesRegex(ValueError, "byte upload limit"):
                read_bounded_sales_csv(upload, max_bytes=5)
            read_csv.assert_not_called()
        self.assertEqual(upload.tell(), 0)

    def test_empty_file_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "empty or has no header"):
            read_bounded_sales_csv(io.BytesIO(b""))

    def test_invalid_utf8_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            read_bounded_sales_csv(io.BytesIO(b"Order_ID\n\xff"))

    def test_malformed_quoted_csv_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "CSV structure is invalid"):
            read_bounded_sales_csv(io.BytesIO(b'Order_ID,Customer\n1,"unfinished'))

    def test_utf8_bom_is_supported(self):
        result = read_bounded_sales_csv(
            io.BytesIO(b"\xef\xbb\xbfOrder_ID,Customer\n1,Aarush\n")
        )
        self.assertEqual(list(result.columns), ["Order_ID", "Customer"])
        self.assertEqual(result.loc[0, "Customer"], "Aarush")

    def test_limit_arguments_are_validated(self):
        with self.assertRaisesRegex(ValueError, "Upload limits"):
            read_bounded_sales_csv(io.BytesIO(b"ID\n1\n"), max_bytes=0)
        with self.assertRaisesRegex(ValueError, "Upload limits"):
            read_bounded_sales_csv(io.BytesIO(b"ID\n1\n"), max_rows=-1)


if __name__ == "__main__":
    unittest.main()
