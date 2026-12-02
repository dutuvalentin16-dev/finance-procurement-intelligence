import unittest
from datetime import date
from src.fpi.ecb_reference import parse_csv
HEADER="CURRENCY,CURRENCY_DENOM,TIME_PERIOD,OBS_VALUE\n"
DAY=date(2026,1,2)
class ReferenceTests(unittest.TestCase):
 def test_valid(self):
  self.assertEqual(parse_csv(HEADER+"RON,EUR,2026-01-02,5.01\n",DAY,DAY),[{"date":"2026-01-02","ron_per_eur":"5.01"}])
 def test_invalid(self):
  for row in ["USD,EUR,2026-01-02,5","RON,EUR,2026-01-02,NaN","RON,EUR,2026-01-03,5","RON,EUR,2026-01-02,0","RON,EUR,2026-01-02,5\nRON,EUR,2026-01-02,5"]:
   with self.subTest(row=row),self.assertRaises(ValueError):
    parse_csv(HEADER+row+"\n",DAY,DAY)
