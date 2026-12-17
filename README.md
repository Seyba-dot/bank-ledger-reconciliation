# Bank to ledger reconciliation

A small Python tool that agrees a bank statement to the cash book, line by line, and lists everything that does not agree, **with a reason an auditor or bookkeeper would recognise**.

All data in `data/` is made up. No real company or client data is used.

## The audit problem it addresses

Cash is tested in almost every audit by agreeing the bank to the books. Done by hand, it is slow, and small items (a bank charge, two swapped digits, a payment entered twice) are easy to miss. This tool does the matching so the person can spend their time on the exceptions.

## How it works

1. **Exact match:** same amount, date and reference.
2. **Close match:** same amount within 4 days, because payments take time to clear.
3. **Everything left is an exception**, with a reason:

| What it finds | Reason it gives |
|---|---|
| Bank charge not yet in the books | Money left the bank with no entry in the books |
| Customer paid directly, not recorded | Unrecorded receipt |
| Cheque written but not yet cashed | Unpresented payment |
| Money banked on the last day | Outstanding lodgement |
| Same reference, different amount | Error. If the gap divides by 9, possibly two digits swapped |
| Same payment entered twice in the books | Possible duplicate entry |
| Same amount but far apart in time | Check the cut off |

It then proves the exceptions explain the **whole** difference between the bank and the books, to the penny.

## Example output (sample data)

```
Matched exactly: 17
Matched within 4 days: 3
Exceptions to investigate: 9

Net movement per bank:       2,237.00
Net movement per ledger:     1,810.50
Difference:                    426.50
Explained by exceptions:       426.50
```

## Run it

Plain Python 3, no installs needed.

```bash
python reconcile.py data/bank.csv data/ledger.csv
python -m unittest test_reconcile.py
```

The exceptions are also saved to `exceptions.csv`, ready to paste into a working paper.

## Value in an audit

- **Risk addressed:** cash and bank completeness and accuracy, and cut off at the year end.
- **Time saved:** the matching that takes hours by hand runs in under a second. The person reviews about 9 lines instead of 49.
- **Quality:** every planted problem is caught, and nine automated tests check this every time the code changes.
