import csv,sqlite3,tempfile,unittest
from pathlib import Path
from src.fpi.generate import generate
from src.fpi.pipeline import load
from src.fpi.incremental import apply_batch,FIELDS

class IncrementalTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.root=Path(self.temp.name);generate(self.root/'raw')
  self.db=self.root/'warehouse.sqlite';load(self.root/'raw',self.db).close()
  with (self.root/'raw'/'invoices.csv').open() as f:self.row=next(csv.DictReader(f))
  self.batch=self.root/'batch.csv'
 def write(self,*rows):
  with self.batch.open('w',newline='') as f:
   w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
 def state(self):
  with sqlite3.connect(self.db) as c:
   return c.execute('SELECT COUNT(*),SUM(amount_cents) FROM invoices').fetchone()
 def test_upsert_and_replay(self):
  before=self.state();self.row['amount']='999.00';self.write(self.row)
  self.assertEqual(apply_batch(self.db,self.batch,'update')['status'],'applied')
  after=self.state();self.assertEqual(before[0],after[0]);self.assertNotEqual(before[1],after[1])
  self.assertEqual(apply_batch(self.db,self.batch,'update')['status'],'replayed');self.assertEqual(after,self.state())
  self.row['amount']='998.00';self.write(self.row)
  with self.assertRaisesRegex(ValueError,'different content'):apply_batch(self.db,self.batch,'update')
  self.assertEqual(after,self.state())
 def test_new_invoice(self):
  before=self.state();self.row['invoice_id']='SYNTHETIC-NEW';self.write(self.row)
  apply_batch(self.db,self.batch,'new');self.assertEqual(self.state()[0],before[0]+1)
 def test_rollback_on_invalid_foreign_key(self):
  before=self.state();self.row['amount']='999.00'
  bad=dict(self.row,invoice_id='SYNTHETIC-BAD',supplier_id='UNKNOWN');self.write(self.row,bad)
  with self.assertRaises(sqlite3.IntegrityError):apply_batch(self.db,self.batch,'bad')
  self.assertEqual(before,self.state())
 def test_duplicate_batch_key(self):
  self.write(self.row,self.row)
  with self.assertRaisesRegex(ValueError,'Duplicate'):apply_batch(self.db,self.batch,'bad')
 def test_unknown_currency(self):
  self.row['currency']='XXX';self.write(self.row)
  with self.assertRaisesRegex(ValueError,'currency'):apply_batch(self.db,self.batch,'bad')
