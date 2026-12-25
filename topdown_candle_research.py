"""Offline, paper-only 24/7 crypto candle context. No network or order API."""
from __future__ import annotations
import argparse
import csv
import json
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from decimal import Decimal

HOUR = timedelta(hours=1)
UTC = timezone.utc

def stamp(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value
    if dt.tzinfo is None:
        raise ValueError("Timezone-aware timestamps required")
    return dt.astimezone(UTC)

@dataclass(frozen=True)
class Candle:
    start: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal

    @property
    def color(self):
        return "green" if self.close > self.open else "red" if self.close < self.open else "neutral"

    def report(self, hours):
        return dict(start=self.start.isoformat(), end=(self.start+hours*HOUR).isoformat(),
                    open=str(self.open), high=str(self.high), low=str(self.low),
                    close=str(self.close), color=self.color,
                    body=str(abs(self.close-self.open)),
                    upper_wick=str(self.high-max(self.open,self.close)),
                    lower_wick=str(min(self.open,self.close)-self.low),
                    range=str(self.high-self.low))

def read_hourly(rows, as_of):
    cutoff = stamp(as_of)
    data = {}
    for row in rows:
        start = stamp(row["timestamp"])
        # Ignore unfinished and future candles, including their OHLC.
        if start + HOUR > cutoff:
            continue
        if start.minute or start.second or start.microsecond:
            raise ValueError("Hourly timestamps must be UTC hour-aligned opening times")
        if start in data:
            raise ValueError("Duplicate completed hourly candle")
        o,h,l,c = (Decimal(str(row[k])) for k in ("open","high","low","close"))
        if not all(x.is_finite() and x > 0 for x in (o,h,l,c)) or l > min(o,c) or h < max(o,c):
            raise ValueError("Invalid OHLC")
        data[start] = Candle(start,o,h,l,c)
    return data

def aggregate(data, start, n):
    bars = [data.get(start+i*HOUR) for i in range(n)]
    if any(b is None for b in bars):
        return None
    return Candle(start, bars[0].open, max(b.high for b in bars),
                  min(b.low for b in bars), bars[-1].close)

def context(rows, as_of, *, symbol, venue, candidate=None):
    if candidate not in (None, "long", "short"):
        raise ValueError("Candidate must be long, short, or omitted")
    if not symbol.strip() or not venue.strip():
        raise ValueError("Explicit symbol and venue required")
    t = stamp(as_of)
    data = read_hourly(rows, t)
    day_end = t.replace(hour=0,minute=0,second=0,microsecond=0)
    day_start = day_end-24*HOUR
    four_end = t.replace(hour=t.hour//4*4,minute=0,second=0,microsecond=0)
    hour_end = t.replace(minute=0,second=0,microsecond=0)
    daily = aggregate(data,day_start,24)
    four = aggregate(data,four_end-4*HOUR,4)
    one = aggregate(data,hour_end-HOUR,1)
    day_four = [aggregate(data,day_start+i*4*HOUR,4) for i in range(6)]
    day_one = [data.get(day_start+i*HOUR) for i in range(24)]
    required = {"1D":daily,"4H":four,"1H":one}
    missing = [tf for tf,b in required.items() if b is None]
    expected = {"long":"green","short":"red"}.get(candidate)
    if missing:
        assessment = "unavailable"
    elif expected is None:
        assessment = "context_only"
    elif daily.color != expected:
        assessment = "daily_conflict_or_neutral"
    elif four.color != expected:
        assessment = "4h_conflict_or_neutral"
    elif one.color != expected:
        assessment = "1h_conflict_or_neutral"
    else:
        assessment = "all_colors_aligned"
    def report(b,h): return b.report(h) if b is not None else None
    return {"mode":"paper_research_only","order_execution":False,"symbol":symbol,"venue":venue,
            "as_of":t.isoformat(),"candidate":candidate,"assessment":assessment,"missing":missing,
            "latest_closed":{"1D":report(daily,24),"4H":report(four,4),"1H":report(one,1)},
            "last_completed_utc_day":{"start":day_start.isoformat(),
                "red_4h_count":sum(b.color=="red" for b in day_four) if daily else None,
                "four_hour":[report(b,4) for b in day_four],
                "hourly":[report(b,1) for b in day_one]},
            "note":"Color is close versus open, not a trend or trade signal. Alignment is an unvalidated observational label, never an order."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",help="Single venue/symbol hourly OHLC CSV; timestamp is opening time with offset")
    p.add_argument("--as-of",required=True)
    p.add_argument("--symbol",required=True)
    p.add_argument("--venue",required=True)
    p.add_argument("--candidate",choices=("long","short"))
    a=p.parse_args()
    with open(a.csv,newline="",encoding="utf-8-sig") as f:
        print(json.dumps(context(csv.DictReader(f),a.as_of,symbol=a.symbol,venue=a.venue,candidate=a.candidate),indent=2))

if __name__=="__main__":
    main()
