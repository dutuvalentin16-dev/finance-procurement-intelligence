import copy
import tempfile
import unittest
from pathlib import Path
from src.fpi.generate import generate
from src.fpi.pipeline import load,compute,render

class PublicExportTests(unittest.TestCase):
 def test_only_canonical_snapshot_can_be_rendered(self):
  with tempfile.TemporaryDirectory() as t:
   path=Path(t);generate(path/'raw');con=load(path/'raw',path/'warehouse.sqlite')
   try:snapshot=compute(con)
   finally:con.close()
   render(snapshot,path/'valid')
   altered=copy.deepcopy(snapshot);altered['invoices'][0]['supplier_name']='Unverified input'
   with self.assertRaisesRegex(ValueError,'canonical synthetic'):
    render(altered,path/'blocked')
   self.assertFalse((path/'blocked').exists())
