# Final repository verification — Winter Hacks

**December 20, 2026 · pre-deadline repository hardening.** This is a new local validation of the source repository, not a change to the submitted video or earlier artifact snapshot. The application remains a historical school-notice replay; no live account, current closure, student identity, or real-world impact is asserted.

## Results

| Check | Observed result |
| --- | --- |
| Automated regression tests with a fresh real DynamoDB Local instance | **268 passed, 0 skipped** (10.21 s pytest run; submitted baseline 177) |
| Independent HTTP/Cedar/Boto3/DynamoDB Local verification | **19/19 passed**; [scenario evidence](../evaluation/local_aws_final.json) |
| Browser walkthroughs | Both family and staff suites passed, online and offline replay, six widths (320–1280 px), Hindi/English, exact PDF match, stale edits, polling, connection-loss recovery and withdrawal |
| Original PDF integrity | **30/30** local historical files matched their pinned SHA-256 digests; no network or writes during this check |
| Warm household benchmark | **1,000 correct paired responses**; four workers; median 6.60 ms, p95 10.11 ms, maximum 21.22 ms; [aggregate](../benchmarks/household_final.json) |
| SAM / CloudFormation validation | cfn-lint completed normally, exit 0 |
| Repeatable packaging | Two builds from the same trusted Linux dependency directory produced byte-identical ZIPs |
| Bundle integrity and isolated imports | Outer manifest, all packaged application assets, native Cedar and SDK imports, directory, strict JSON, inspection and worker entry point passed in Python isolated mode |
| Local OCR diagnostic | 18/24 clean generated images produced exact candidate fields; 6 needed manual review; 0 wrong candidates. All four original scans matched their pins; deliberate OCR of all four required manual interpretation. The rerun matched [the saved observations](../evaluation/ocr.jsonl) byte-for-byte |

The earlier benchmark's p95 was 9.97 ms. The current 10.11 ms is a separate warm local measurement, not evidence of an improvement in latency or of deployed performance. Benchmarks do not measure human time savings.

The two current candidate ZIPs had SHA-256 `72db6e144eb13bad214ad38a31a3b24c969f566369c2e5b8d0f36ff30b6ba689`. They were temporary verification builds, not replacements for the submission artifacts. Determinism is for identical input bytes on the same packaging toolchain, not a guarantee that fresh dependency resolution is identical across platforms.

## Changes validated

- Strict JSON rejects duplicate fields (including nested objects), malformed UTF-8/base64, non-finite values and ambiguous oversized requests. Local transport rejects cross-origin/ambiguous headers and truncated requests, with bounded socket idle time.
- Staff routes require expected gateway JWT ID-token claims, including reviewer district and subject. Cross-district or missing authority is denied before database access; Cedar still computes the publication decision.
- Review and family responses use an explicit public allowlist. Private audit actors, receipt digests, snapshot keys and future unknown internal fields stay out of publication and household responses.
- Optional Polly synthesis requires the displayed source digest and a current numeric revision, not caller-supplied speech text. No live service calls were made.
- Concurrent identical retries, competing conditional writes and the 20-revision history limit were exercised against DynamoDB Local. Sequential verification handles recently closed loopback connections without incorrectly claiming an active port.
- Source verification is offline-capable and checks cached originals without mutating them; a failed download does not replace a good original.
- Lambda ZIP creation uses fixed timestamps and stable entries, and the outer verifier rejects missing, duplicate, unpinned or corrupted members. Bundle smoke uses an isolated interpreter rather than inadvertently importing development dependencies.

## Reproduce

The audited environment was Python 3.12.16, Java 21, DynamoDB Local 1.25.1, Chromium 143, Cedar via cedarpy 4.12.2, Boto3 1.45.3 / Botocore 1.45.5, Lambda Powertools 3.42.1 and cfn-lint 1.64.0. Use the [dependency attribution](ATTRIBUTION.md) and [DynamoDB Local installation guide](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.DownloadingAndRunning.html); obtain a supported current version and run the checks. The exact newer emulator version was not part of this local audit.

From the repository root, after creating your Python 3.12 virtual environment:

```sh
python -m pip install -r requirements-verify.txt
python -m playwright install chromium
python tools/fetch.py --calendars
python tools/fetch.py --calendars --verify-only
python tools/check_release.py --ddb-dir /path/to/dynamodb-local
```

The fetch command is an explicit network operation for the public source files (which remain outside Git). The verifier is local once the dependencies, browser, emulator and archived PDFs are available. Each launcher phase starts disposable state and stops its processes on completion; do not run simultaneous instances on ports 8000/8787.

For the full Linux x86-64 CPython 3.12 package verification, use a clean dependency target and supply its path:

```sh
python -m pip install -r src/requirements.txt --target ../ksh-deps
python tools/check_release.py --ddb-dir /path/to/dynamodb-local --deps-dir ../ksh-deps
```

If school PDFs are unavailable, `--skip-sources` is explicit and omits the cached PDF integrity check; the browser still tests altered-file rejection. Exact original-file matching is only exercised when the pinned original is present. Optional Tesseract evaluation needs both Hindi and English language packs and fonts; reproduce it separately with the [OCR instructions](../evaluation/README.md).

## Boundaries and handoff

No AWS service was provisioned in this audit. DynamoDB Local is an AWS-provided emulator; Cedar, Boto3 and Lambda Powertools executed locally. AWS managed-service API contracts and event delivery use Moto/SDK stubs. The SAM definition and packaged Lambda are verified locally, but actual AWS infrastructure, IAM enforcement, model access, cost and managed-service latency remain deployment checks. No human participants have been counted; [human validation](USER_VALIDATION.md) is pending. The previous [submitted artifact baseline](RELEASE.md) remains auditable separately.
