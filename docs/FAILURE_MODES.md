# Failure drills

| Drill | Expected behavior | Evidence |
| --- | --- | --- |
| Forward a different district or a later year | Flag the mismatch and inspect the text | tests/test_inspect.py |
| Upload an incomplete or unclear line | No automatic draft for incomplete or flagged text | tests/test_aws.py |
| Change an archived file by one byte | No exact match | tests/test_aws.py |
| Two staff approve different modes at version zero | One write, one conflict | tests/test_engine.py |
| Six retries race with one request ID | A single saved revision, with replay receipts | tests/test_engine.py |
| Change the source while the user is looking at a page | Reject stale digest, withhold old schedule or audio | tests/test_household.py, tests/test_aws.py |
| Withdraw a previously approved timetable | Keep the order, withdraw the senior mode and record the review | tests/test_revisions.py, tools/browser_smoke.py |
| A queue receives duplicates, a bad envelope and an older revision | Retry the bad record and never downgrade the ledger | tests/test_bulletins.py |
| Lose the school revision API while viewing a previously published timetable | Clear stale cards and history; stop audio; retry without overlapping polls | tools/browser_smoke.py |
| Open the portable demo without connectivity | Tour, comparisons, local matching and voluntary study work | tools/family_smoke.py |

For an actual cloud failure, check the saved CloudWatch request query, then the source digest and authoritative version, followed by the ledger and dead-letter queue. Redrive only reviewed failures after resolving the cause. Never treat a queue entry as an instruction to change a timetable. Verify live recovery before claiming deployment readiness.
