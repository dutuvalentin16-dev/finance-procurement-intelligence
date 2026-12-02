"""Optional public reference-data connector. No secrets or commerce records sent."""
import argparse
import csv
from datetime import date
from decimal import Decimal
import io
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ENDPOINT = "https://data-api.ecb.europa.eu/service/data/EXR/D.RON.EUR.SP00.A"

def parse_csv(content: str, start: date, end: date):
    result = {}
    for row in csv.DictReader(io.StringIO(content)):
        if row.get("CURRENCY") != "RON" or row.get("CURRENCY_DENOM") != "EUR":
            raise ValueError("Unexpected currency series")
        day = date.fromisoformat(row["TIME_PERIOD"])
        rate = Decimal(row["OBS_VALUE"])
        if not start <= day <= end or not rate.is_finite() or rate <= 0 or day in result:
            raise ValueError("Invalid or duplicate observation")
        result[day] = str(rate)
    if not result:
        raise ValueError("No reference observations")
    return [{"date": day.isoformat(), "ron_per_eur": result[day]} for day in sorted(result)]

def fetch(start: date, end: date):
    if end < start or (end-start).days > 366:
        raise ValueError("Expected date range of at most 366 days")
    url = ENDPOINT + "?" + urlencode({"startPeriod":start.isoformat(),"endPeriod":end.isoformat(),"format":"csvdata"})
    request = Request(url, headers={"Accept":"text/csv","User-Agent":"Finance-Intelligence-Demo/2.0"})
    with urlopen(request, timeout=15) as response:
        payload = response.read(2_000_001)
    if len(payload) > 2_000_000:
        raise ValueError("Response exceeds size limit")
    return {"source":"European Central Bank reference rates", "series":"D.RON.EUR.SP00.A",
            "source_url":url, "observations":parse_csv(payload.decode("utf-8-sig"),start,end)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start",type=date.fromisoformat,required=True)
    parser.add_argument("--end",type=date.fromisoformat,required=True)
    parser.add_argument("--output",type=Path,default=Path("data/reference/ecb.json"))
    args=parser.parse_args()
    result=fetch(args.start,args.end)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    temporary=args.output.with_suffix(".tmp")
    temporary.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    temporary.replace(args.output)

if __name__ == "__main__":
    main()
