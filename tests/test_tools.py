import sys, unittest, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from verify_xex import inspect, EXPECTED_TITLE, EXPECTED_SHA
from inspect_imports import inspect as imports
from extract_xex import read_at
class Validation(unittest.TestCase):
    def test_bad_xex(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.xex"; p.write_bytes(b"bad")
            with self.assertRaises(ValueError): inspect(p)
    def test_bad_import_header(self):
        with self.assertRaises(ValueError): imports(b"bad")
    def test_negative_read(self):
        with self.assertRaises(ValueError): read_at(Path("."),-1,1)
    def test_profile(self):
        self.assertEqual(EXPECTED_TITLE,0x445007F7)
        self.assertEqual(len(EXPECTED_SHA),64)
if __name__=="__main__": unittest.main()
