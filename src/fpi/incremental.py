"""Local invoice-only incremental UPSERT with replay protection and atomic reconciliation.

This module never calls the public renderer and never writes to the canonical fixture.
Use a disposable local warehouse; reference dimensions, POs and budgets must already exist.
"""
import argparse
import csv
import hashlib
import io
import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path
from .pipeline import compute, cents

FIELDS=("invoice_id","supplier_id","brand_id","po_id","currency","amount","invoice_date","status","source")

def apply_batch(dbfile: Path, batch: Path, batch_id: str) -> dict:
    if not batch_id.strip() or len(batch_id)>100:
        raise ValueError("Invalid batch ID")
    if not dbfile.is_file():
        raise ValueError("Initialize a local warehouse first")
    payload=batch.read_bytes()
    if len(payload)>5_000_000:
        raise ValueError("Batch exceeds size limit")
    digest=hashlib.sha256(payload).hexdigest()
    reader=csv.DictReader(io.StringIO(payload.decode("utf-8-sig"),newline=""))
    if tuple(reader.fieldnames or ())!=FIELDS:
        raise ValueError("Unexpected invoice CSV columns")
    rows=list(reader)
    if not rows or len(rows)>10_000:
        raise ValueError("Expected 1–10000 invoices")
    ids=set();records=[]
    for r in rows:
        if None in r or any(r[k] is None for k in FIELDS):
            raise ValueError("Malformed CSV row")
        if not r["invoice_id"] or r["invoice_id"] in ids:
            raise ValueError("Duplicate or missing invoice ID")
        ids.add(r["invoice_id"])
        amount=Decimal(r["amount"])
        if not amount.is_finite() or amount<=0 or amount>Decimal("1000000000") or amount!=amount.quantize(Decimal(".01")):
            raise ValueError("Invalid invoice amount")
        if date.fromisoformat(r["invoice_date"]).isoformat()!=r["invoice_date"]:
            raise ValueError("Invalid invoice date")
        if r["status"] not in ("PAID","APPROVED","PENDING") or r["source"] not in ("ERP","CSV","Spreadsheet"):
            raise ValueError("Invalid status/source")
        records.append((r["invoice_id"],r["supplier_id"],r["brand_id"],r["po_id"] or None,r["currency"],cents(amount),r["invoice_date"],r["status"],r["source"]))
    with sqlite3.connect(dbfile,timeout=10) as con:
        con.execute("PRAGMA foreign_keys=ON")
        con.execute("BEGIN IMMEDIATE")
        con.execute("""CREATE TABLE IF NOT EXISTS invoice_batch_audit (
          batch_id TEXT PRIMARY KEY, checksum TEXT NOT NULL, row_count INTEGER NOT NULL,
          processed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        seen=con.execute("SELECT checksum,row_count FROM invoice_batch_audit WHERE batch_id=?",(batch_id,)).fetchone()
        if seen:
            if seen[0]!=digest:
                raise ValueError("Batch ID reused with different content")
            return {"status":"replayed","rows":seen[1]}
        currencies={r[0] for r in con.execute("SELECT currency FROM fx")}
        if any(r[4] not in currencies for r in records):
            raise ValueError("Unknown invoice currency")
        con.executemany("""INSERT INTO invoices VALUES (?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET supplier_id=excluded.supplier_id,
            brand_id=excluded.brand_id,po_id=excluded.po_id,currency=excluded.currency,
            amount_cents=excluded.amount_cents,invoice_date=excluded.invoice_date,
            status=excluded.status,source=excluded.source""",records)
        # Compare modeled actuals to every source invoice; rejects missing dimensions,
        # missing budget periods and any reconciliation drift before commit.
        result=compute(con)
        if result["kpis"]["invoice_count"]!=con.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]:
            raise ValueError("Invoice count reconciliation failed")
        con.execute("INSERT INTO invoice_batch_audit(batch_id,checksum,row_count) VALUES (?,?,?)",(batch_id,digest,len(records)))
        return {"status":"applied","rows":len(records),"spend_eur":result["kpis"]["spend"]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db",type=Path,required=True)
    parser.add_argument("--batch",type=Path,required=True)
    parser.add_argument("--batch-id",required=True)
    args=parser.parse_args()
    print(apply_batch(args.db,args.batch,args.batch_id))
if __name__=="__main__":main()
