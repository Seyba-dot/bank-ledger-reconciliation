"""
Bank to ledger reconciliation
=============================
Matches every line on a bank statement to a line in the cash book (ledger),
then lists what does not match, so a person can investigate it.

Why: in an audit, cash is tested by agreeing the bank to the books. Done by hand
this is slow and items get missed. The script does the matching; the person
does the judging.

How it matches, in three passes (strictest first):
  1. Exact:     same amount, same date, same reference
  2. Close:     same amount, dates within DATE_WINDOW days (payments take time to clear)
  3. Leftovers: anything still unmatched is reported as an exception

Run:  python reconcile.py data/bank.csv data/ledger.csv
Only uses the Python standard library.
"""

import csv
import sys
from datetime import date, timedelta
from decimal import Decimal

DATE_WINDOW = 4  # days a payment may take to clear between the books and the bank


def read_lines(path):
    """Read a CSV with columns date, reference, description, amount."""
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):  # row 1 is the header
            rows.append({
                "row": i,
                "date": date.fromisoformat(r["date"]),
                "ref": r["reference"].strip().upper(),
                "desc": r["description"].strip(),
                "amount": Decimal(r["amount"]),  # Decimal, not float: no rounding errors with money
                "matched_to": None,
            })
    return rows


def match(bank, ledger):
    """Pair bank lines with ledger lines. Each line can be used once."""
    passes = [
        ("exact", lambda b, l: b["amount"] == l["amount"] and b["date"] == l["date"] and b["ref"] == l["ref"]),
        ("close", lambda b, l: b["amount"] == l["amount"] and abs((b["date"] - l["date"]).days) <= DATE_WINDOW),
    ]
    pairs = []
    for name, rule in passes:
        for b in bank:
            if b["matched_to"]:
                continue
            for l in ledger:
                if not l["matched_to"] and rule(b, l):
                    b["matched_to"], l["matched_to"] = l["row"], b["row"]
                    pairs.append((name, b, l))
                    break
    return pairs


def exceptions(bank, ledger):
    """Explain each unmatched line in words an auditor would use."""
    out = []
    led_left = [l for l in ledger if not l["matched_to"]]
    for b in bank:
        if b["matched_to"]:
            continue
        # Same amount in the books but too far apart in time?
        late = [l for l in led_left if l["amount"] == b["amount"]]
        if late:
            gap = abs((b["date"] - late[0]["date"]).days)
            reason = f"Amount is in the books, but {gap} days apart: check the cut off"
        # Same reference but a different amount?
        elif any(l["ref"] == b["ref"] and b["ref"] for l in led_left):
            l = next(l for l in led_left if l["ref"] == b["ref"])
            diff = b["amount"] - l["amount"]
            reason = f"Reference matches but amounts differ by {diff}: check for an error"
            if diff % 9 == 0:
                # A gap that divides by 9 is the classic sign of two digits swapped (e.g. 54 typed as 45)
                reason += " (the gap divides by 9: possibly two digits swapped)"
        elif b["amount"] < 0:
            reason = "Money left the bank with no entry in the books: unrecorded payment or bank charge?"
        else:
            reason = "Money arrived with no entry in the books: unrecorded receipt?"
        out.append(("bank", b, reason))
    for l in led_left:
        twin = [m for m in ledger if m is not l and m["ref"] == l["ref"] and m["amount"] == l["amount"] and m["date"] == l["date"]]
        if twin:
            out.append(("ledger", l, f"Same date, reference and amount as ledger row {twin[0]['row']}: possible duplicate entry"))
            continue
        bank_left = [b for b in bank if not b["matched_to"]]
        same_amt = [b for b in bank_left if b["amount"] == l["amount"]]
        same_ref = [b for b in bank_left if b["ref"] == l["ref"] and l["ref"]]
        if same_amt:
            out.append(("ledger", l, f"Other side of bank row {same_amt[0]['row']} (same amount, dates too far apart)"))
            continue
        if same_ref:
            out.append(("ledger", l, f"Other side of bank row {same_ref[0]['row']} (same reference, different amount)"))
            continue
        if l["amount"] < 0:
            reason = "In the books but not yet through the bank: unpresented payment?"
        else:
            reason = "In the books but not yet through the bank: outstanding lodgement?"
        if l["date"] > max(b["date"] for b in bank):
            reason += " (dated after the statement ends, so a timing difference)"
        out.append(("ledger", l, reason))
    return out


def summary(bank, ledger, pairs, exc):
    bank_total = sum(b["amount"] for b in bank)
    led_total = sum(l["amount"] for l in ledger)
    lines = [
        "BANK TO LEDGER RECONCILIATION",
        "=" * 60,
        f"Bank lines: {len(bank)}    Ledger lines: {len(ledger)}",
        f"Matched exactly: {sum(1 for p in pairs if p[0] == 'exact')}",
        f"Matched within {DATE_WINDOW} days: {sum(1 for p in pairs if p[0] == 'close')}",
        f"Exceptions to investigate: {len(exc)}",
        "",
        f"Net movement per bank:   {bank_total:>12,.2f}",
        f"Net movement per ledger: {led_total:>12,.2f}",
        f"Difference:              {bank_total - led_total:>12,.2f}",
        f"Explained by exceptions: {sum((x[1]['amount'] if x[0] == 'bank' else -x[1]['amount']) for x in exc):>12,.2f}",
        "",
        "EXCEPTIONS",
        "-" * 60,
    ]
    for side, x, reason in exc:
        lines.append(f"[{side} row {x['row']}] {x['date']}  {x['ref']:<10} {x['amount']:>10,.2f}  {x['desc']}")
        lines.append(f"    -> {reason}")
    return "\n".join(lines)


def write_csv(path, exc):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source", "row", "date", "reference", "description", "amount", "reason"])
        for side, x, reason in exc:
            w.writerow([side, x["row"], x["date"], x["ref"], x["desc"], x["amount"], reason])


def main(bank_path, ledger_path, out_path="exceptions.csv"):
    bank, ledger = read_lines(bank_path), read_lines(ledger_path)
    pairs = match(bank, ledger)
    exc = exceptions(bank, ledger)
    print(summary(bank, ledger, pairs, exc))
    write_csv(out_path, exc)
    print(f"\nSaved the exceptions to {out_path}")
    return pairs, exc


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("Run: python reconcile.py data/bank.csv data/ledger.csv")
    main(sys.argv[1], sys.argv[2])
