# Winter Hacks release checks

**December 20, 2026 · Local AWS-based release.** The application is a historical replay, not a current school-closure service. The release was exercised against an isolated in-memory AWS DynamoDB Local instance, with Cedar, Boto3 and AWS Lambda Powertools executing in the Python process. No AWS service was provisioned. The SAM template is retained for a later activated account.

## Start the exact demo

Follow the [README setup](../README.md#run-in-a-fresh-checkout), then run:

```sh
python tools/local_aws.py --ddb-dir /path/to/dynamodb-local
```

Open http://127.0.0.1:8787/ and http://127.0.0.1:8787/staff. Open **How it works** on the school desk to inspect the actual Cedar policy and storage mode. The terminal displays structured Powertools review outcomes, HTTP status and timing. Staff roles are simulated, so keep the app on a trusted local computer. Quit and restart before recording or repeating the demo. Never expose the local database or server to the internet.

## Submitted artifact baseline (December 20)

| Check | Result | Reproduction |
| --- | --- | --- |
| Python regression suite, with real DynamoDB Local conditional writes | 177 passed (no skips) | launcher `--mode tests` |
| Real HTTP + Cedar + DynamoDB Local flow, independent Boto3 read | 15 of 15 [checks passed](../evaluation/local_aws.json) | launcher `--mode verify` |
| Served and offline browser family desk, school desk, revision and outage recovery | Both browser scripts passed, six viewport widths (320–1280 px), Hindi/English family views | launcher `--mode browser` |
| Downloaded historical source PDF digests | 30 of 30 matched the archived manifests | `python tools/fetch.py --calendars` |
| Warm loopback two-child read benchmark | 1,000 correct responses, 4 workers; see [raw aggregate](../benchmarks/household.json) | launcher `--mode benchmark` |
| SAM template lint and packaged Lambda smoke | cfn-lint passed; outer checksums, isolated imports, assets, Cedar, inspection and queue entry point passed | `tools/release.py` and `cfn-lint --template template.yaml --regions us-east-1` |
| OCR | Earlier generated-image evaluation: 18 of 24 exact, six requiring manual review | [evaluation](../evaluation/README.md) |

The executed environment was Python 3.12.16, Java 21, DynamoDB Local 1.25.1 and Chromium 143. AWS now recommends the current DynamoDB Local v3.x release; the exact newer version was not exercised in this run. Obtain a supported version from [AWS](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.DownloadingAndRunning.html) and run the verifier before use. DynamoDB Local is an AWS-provided database emulator; Cedar, Boto3 and Lambda Powertools are the AWS-related open-source software actually used. Tests with Moto and SDK stubs are simulated cloud behavior, not deployed AWS evidence.

## Release decisions

- No major new product features. The last changes improve reliable replay, stale-history/audio handling, privacy-safe telemetry and one-command local testing.
- A failure to refresh a shared family view removes old answers and revision history and stops audio. The offline HTML still displays archival clauses only.
- The local launcher starts a new disposable database per invocation, refuses busy ports, supplies dummy local credentials and tears down processes. It does not manage a live cloud account.
- Optional Bedrock, Polly, Textract and AWS event delivery remain off or mocked locally. The deployable package is not proof of AWS deployment.
- Human impact remains unmeasured. Synthetic browser study sessions are not participants. The 32 unsupported class/date claims belong to one deliberately constructed example.

## Review artifacts

The standalone HTML needs no server and contains the archival family demo. The optional AWS ZIP contains the SAM template and packaged Lambda code, not an executed deployment. Artifact SHA-256 values for the final build:

- `Kal_School_Hai_Final.html`: `d0af832b8eedee1547b0bc215370032a9ff35978d51625f813f48d8e36bea7cb`
- `Kal_School_Hai_Final_AWS.zip`: `5d4a5846920bf0258ef398416b464d09f5bab68279c43891b26309533609e36e`

## Final repository verification

The original submitted artifacts and their checksums above are unchanged. Additional pre-deadline repository hardening has its own [reproducible verification report](FINAL_CHECKS.md). The current source can rebuild a fresh package; the pinned earlier archive is a separate snapshot.

## Remaining handoff

The solo participant reports submitting the project to Winter Hacks on December 20, 2026, including a narrated demo under three minutes. The video is separate from the repository and package. Review the [architecture diagram](architecture.svg) alongside the submitted demo. Cloud activation remains pending. Collect only consented adult feedback; only genuine aggregate results should update [human validation](USER_VALIDATION.md). The existing benchmark and synthetic cases do not establish real-world impact.
