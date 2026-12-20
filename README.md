# Kal School Hai? · कल स्कूल है?

**Can the same cold-wave order give a Class 6 student a holiday and send their Class 10 sibling to an online lesson?** In Budaun, yes. Changing “24 **and** 27 January” to “24 **through** 27 January” adds two days that the order never mentions.

Kal School Hai? lets a school check a forwarded holiday message before sharing it. A family can follow one link for two children, see the supporting clause in English and Hindi and see later timetable corrections.

> Archive demo only. The four Uttar Pradesh district orders are historical. The school choices and forwarded messages are fictional examples. Always confirm current arrangements with the school or district.

## Winter Hacks 2026 — judge's quick review

**Working local AWS implementation:** Cedar evaluates publication policies, Boto3 performs conditional writes and consistent reads against DynamoDB Local, and AWS Lambda Powertools records privacy-bounded outcomes. Cloud deployment is pending; the validated SAM template is ready for later activation.

| Reproducible release evidence | Result |
| --- | --- |
| Automated regression tests | 268 passed (no skips) |
| Independent local AWS integration scenarios | 19 passed |
| Archived source PDF digests | 30 matched |
| Warm local household-read benchmark | 1,000 correct responses; p95 10.11 ms |

Start with the submitted demo video, [submission write-up](SUBMISSION.md) and [final repository verification report](docs/FINAL_CHECKS.md). The original video/artifact baseline and its recorded checksums are preserved in [release evidence](docs/RELEASE.md). To reproduce the end-to-end workflow, follow the [local setup](#run-in-a-fresh-checkout) and [hard-case walkthrough](#try-the-hard-case). The demo uses historical orders and simulated staff roles; real-world impact and live cloud operation have not yet been validated.

## Try it in a minute

Open the family desk after [starting the app](#run-in-a-fresh-checkout). No sign-in is required. Choose **Take a 60-second tour** to try both corrections, an outdated forward and a simulated revision. Select **25 Jan**, then **27 Jan**. Watch the two siblings get different answers. Expand **Check a forward**. Try changing the dates and the classes in the sample independently. Then select **School desk** to inspect individual claims or try publication locally.

**30 source documents** include four [district orders](src/orders.json), 23 school calendars and three regional calendars. The [calendar index](src/calendars.json) records the page, inclusive dates, scope, URL and SHA-256 of each PDF. A calendar describes only the named institution or region. It cannot grant a district-wide closure. Try 6 January 2026 at KV No. 2 Kharagpur and KV CLRI Chennai. Select **Compare another school on this date**. The first calendar lists a break, while the second break ends on 1 January. Nothing follows about opening, bus service or subsequent changes.

**Working without a connection** is possible once you generate the standalone file with `python tools/offline.py Kal_School_Hai_Pilot.html` after installing dependencies. Open it locally. It contains the family desk, sample correction, on-device PDF matching and a [voluntary timed study](docs/PILOT.md). It carries no school revisions and cannot publish. External PDF links require internet access. Audio depends on installed voices. The school desk at /staff and live demo revisions need the server.


[Winter Hacks write-up](SUBMISSION.md) · [Four original sources and hashes](src/orders.json) · [Publication policy](src/review.cedar) · [AWS deployment](docs/DEPLOY.md) · [Final local release checks](docs/RELEASE.md)

## How to evaluate this build

* [System architecture](docs/ARCHITECTURE.md), [full architecture diagram](docs/architecture.svg) and [design decisions](docs/DESIGN_DECISIONS.md)
* [Open-source and source-document attribution](docs/ATTRIBUTION.md)
* [Privacy controls](docs/SECURITY.md), [failure drills](docs/FAILURE_MODES.md), [capacity](docs/SCALABILITY.md) and [cost assumptions](docs/COST_ANALYSIS.md)
* [OCR evaluation](evaluation/README.md), [latest local benchmark](benchmarks/household_final.json) and [human study status](docs/USER_VALIDATION.md)

The school desk has an approval queue, a private review history and a bilingual correction preview. To withdraw a published timetable, load the same order, match its exact scope, choose **Withdraw school timetable**, review the source and confirm. The district order remains visible.

## Run in a fresh checkout

Use 64-bit Python 3.12 and a modern browser. No AWS account or Node build is needed. Start in the repository root. Install the dependencies in a virtual environment. The recommended demo uses AWS's DynamoDB Local, Cedar, Boto3 and Lambda Powertools on your own computer.

Install Java 17 or newer and download/extract [DynamoDB Local](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.DownloadingAndRunning.html), verifying the published checksum. Pass the extracted directory to the launcher. It starts a fresh in-memory database, starts the loopback server, isolates AWS credentials, disables local database telemetry and stops both processes when you quit. Use a trusted computer; keep ports 8000 and 8787 private. No AWS services are provisioned.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe tools/local_aws.py --ddb-dir "C:\path\to\dynamodb-local"
```

**Linux or macOS**

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python tools/local_aws.py --ddb-dir /path/to/dynamodb-local
```

Open [the family desk](http://127.0.0.1:8787/) or [school desk](http://127.0.0.1:8787/staff). The system label confirms DynamoDB Local and simulated roles. Every restart resets the demonstration. For the SQLite-only fallback, run `python src/local.py` instead; it writes to school.sqlite (or the path specified by SCHOOL_DB). Use your virtual environment's Python for every command below. Do not expose the demo server publicly.

## Try the hard case

1. Open [School desk](http://127.0.0.1:8787/staff). Start with the Budaun order issued 23 January 2024. The invented forward claims holidays for classes 1–12 on 24–27 January. Select a cell to inspect its evidence. The checker flags **32 of 48** class and date combinations. No decision about opening on the 25th or 26th follows from this order.
2. Try approving that draft with the demo reviewer. Cedar denies it. Select only the two named dates. Eight claims about classes 9–12 still lack support.
3. Choose **Match the order**, select online teaching for senior classes and review the original PDF. Confirm the checkbox and publish. **Family view** now shows a holiday for Class 6 and an online lesson for Class 10 on the 24th.
4. Open the family link in another tab. Change the schedule to the permitted on-campus window and publish again. The shared /staff family view checks for updates every six seconds while visible and clears old schedule details and audio if the check fails. The public landing page checks when loaded, on input changes and on return to the tab. A reviewer with the earlier revision must reload.
5. Switch to Kanpur Nagar, 6 January 2025. A genuine five-day range supports 40 combinations for classes 1–8. Switch to a council school to see why the same answer cannot be applied there.

### Check a document

Run `python tools/fetch.py` to retrieve the four district PDFs. Add `--calendars` for the additional 26 PDFs. Use **Match a PDF on this device** in the family desk to identify any of the 30 without uploading. The separate staff workflow accepts the four district PDFs. The tool stops on any digest mismatch. In **Paste or upload**, try originals/bd24.pdf, then open its matching order. A SHA-256 match establishes byte identity with an archived file. It cannot establish legal authenticity, current validity or the accuracy of a forwarded summary.

Choose **Inspect fields** on a public paste or upload. Each extracted field links to the words read from the document. This step can flag years, missing classes and possible corrections. It never approves a new order. The draft parser supports a single positive January claim with district, numeric class range, dates and year. For example, paste either of these lines separately.

```text
बदायूँ कक्षा १ से ८ तक २४ व २७ जनवरी २०२४ को छुट्टी।
Budaun classes 1 to 8 24 and 27 January 2024 holiday
```

Use the structured fields for other wording. Unmatched local files need Tesseract on PATH with hin and eng language data. Use a one-page PDF, PNG or JPEG up to 2.5 MB. OCR may be wrong. Only use public material without personal details. Neither transcribed text nor uploaded bytes enter the publication record.

## How decisions work

[![Verified local execution and separately labeled planned AWS cloud deployment](docs/architecture.svg)](docs/ARCHITECTURE.md)


- The checker compares one order at a time. Missing dates, district mismatches, overlapping archive entries and separate council provisions block affected claims. A supported subset can be inspected. Publication requires the full reviewed holiday scope.
- The family page displays the archived district rule independently of a school decision. Only an approved schedule can select an option for senior students. If the source hash changes, the previous timetable is withheld.
- The server computes all approval facts. [Cedar](src/review.cedar) checks reviewer role, district, explicit review, exact scope, schedule and freshness. A conditional write protects against a race after that decision. An identical retry by the same authorized reviewer can recover the latest receipt without advancing the revision. An obsolete or changed request fails. Receipt digests stay out of family responses. Both children share one consistent DynamoDB read.
- Each order and school category has one demo schedule and up to 20 revisions. A real rollout would require school-specific identity, authority validation, supersession review and a current official feed. The prototype has no student directory or messaging integration.

## What runs where

| Component | Evidence |
| --- | --- |
| Cedar via cedarpy, AWS Lambda Powertools and Boto3 | Open-source tools used in local runs. Powertools emits structured, privacy-bounded request and decision logs. The same application handles HTTP API payloads. |
| DynamoDB Local | AWS-provided local database emulator, independently checked with Boto3 after competing writes and withdrawal. SQLite is the simple fallback. |
| Lambda, API Gateway, Cognito, IAM, DynamoDB, S3 and CloudWatch | Defined in [AWS SAM](template.yaml). Handler and storage tested locally with simulated cloud services. Account deployment is pending. |
| EventBridge Pipes, SQS and a separate worker | Optional private ledger. Delivery tests use simulated AWS endpoints. No outbound notifications. |
| Amazon Textract, Bedrock and Polly | Optional document transcription and Hindi audio. SDK requests tested with stubs. Both cloud features default to off. Browser speech depends on available voices. |

## Reproduce the checks

Each command below starts its own clean DynamoDB Local database and discards it on exit. Replace the directory with your extracted copy. Stop other processes using ports 8000 and 8787 first.

```sh
python tools/local_aws.py --ddb-dir /path/to/dynamodb-local --mode verify
python tools/local_aws.py --ddb-dir /path/to/dynamodb-local --mode tests
python tools/local_aws.py --ddb-dir /path/to/dynamodb-local --mode benchmark
```

The first command runs a real HTTP-to-Cedar-to-DynamoDB Local workflow, checks 19 scenarios and independently reads the committed record. The second runs the regression suite, including actual DynamoDB conditional-write races, identical retries and bounded history. A separate `python -m pytest -q` run without DynamoDB Local skips the three real-database tests.

For the browser suite:

```sh
python -m pip install -r requirements-verify.txt
python -m playwright install chromium
python tools/local_aws.py --ddb-dir /path/to/dynamodb-local --mode browser
```

This checks the served and offline family views, stale staff approvals, automatic corrections, temporary connection loss and recovery, full withdrawal, Hindi and English, scope boundaries and six viewport widths. Download the original Budaun PDF via `python tools/fetch.py` before running it to also exercise exact PDF matching. See [release evidence](docs/RELEASE.md) and the separate [human study protocol](docs/PILOT.md).

### Complete offline release verification

With the previously downloaded source PDFs, Java/DynamoDB Local, Chromium and the pinned verification dependencies installed, run:

```sh
python tools/check_release.py --ddb-dir /path/to/dynamodb-local
```

To also build and verify two byte-identical Lambda packages, pass `--deps-dir /path/to/linux-x86_64-python312-deps` in an appropriate Linux environment. See [the final verification report](docs/FINAL_CHECKS.md) for the prerequisites, exact results, source-file check and artifact limitations.

## Credits and AI assistance

The source PDFs are government publications linked in the manifest. OpenAI Codex assisted with research, implementation, testing, documentation and demo preparation. The sample forward is synthetic. A deterministic checker and the Cedar policy make the decisions. See the [project write-up](SUBMISSION.md) for scope and limitations.
