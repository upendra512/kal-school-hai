# Kal School Hai? · कल स्कूल है?

**Can the same cold-wave order give a Class 6 student a holiday and send their Class 10 sibling to an online lesson?** In Budaun, yes. Changing “24 **and** 27 January” to “24 **through** 27 January” adds two days that the order never mentions.

Kal School Hai? lets a school check a forwarded holiday message before sharing it. A family can follow one link for two children, see the supporting clause in English and Hindi and see later timetable corrections.

> This is a historical replay of four Uttar Pradesh orders. The messages, school choices and reviewers are examples. Confirm current arrangements with the school or district.

[Winter Hacks write-up](SUBMISSION.md) · [Four original sources and hashes](src/orders.json) · [Publication policy](src/review.cedar) · [AWS deployment](docs/DEPLOY.md)

## Run in a fresh checkout

Use 64-bit Python 3.12 and a modern browser. No AWS account or Node build is needed for local use. Start in the repository root.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe src/local.py
```

**Linux or macOS**

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
python src/local.py
```

Open [127.0.0.1:8787](http://127.0.0.1:8787/). The loopback server uses simulated roles and writes to school.sqlite. Keep it private. Set SCHOOL_DB to a fresh path to start over without losing a prior run. In the commands below, use your virtual environment's Python.

## Try the hard case

1. Start with the Budaun order issued 23 January 2024. The invented forward claims holidays for classes 1–12 on 24–27 January. Select a cell to inspect its evidence. The checker flags **32 of 48** class and date combinations. No decision about opening on the 25th or 26th follows from this order.
2. Try approving that draft with the demo reviewer. Cedar denies it. Select only the two named dates. Eight claims about classes 9–12 still lack support.
3. Choose **Match the order**, select online teaching for senior classes and review the original PDF. Confirm the checkbox and publish. **Family view** now shows a holiday for Class 6 and an online lesson for Class 10 on the 24th.
4. Open the family link in another tab. Change the schedule to the permitted on-campus window and publish again. The family page checks for updates every six seconds while visible. A reviewer with the earlier revision must reload.
5. Switch to Kanpur Nagar, 6 January 2025. A genuine five-day range supports 40 combinations for classes 1–8. Switch to a council school to see why the same answer cannot be applied there.

### Check a document

Run `python tools/fetch.py` to retrieve the four district PDFs. The tool stops on any digest mismatch. In **Paste or upload**, try originals/bd24.pdf, then open its matching order. A SHA-256 match establishes byte identity with an archived file. It cannot establish legal authenticity, current validity or the accuracy of a forwarded summary.

The parser supports a single positive January claim with district, numeric class range, dates and year. For example, paste either of these lines separately.

```text
बदायूँ कक्षा १ से ८ तक २४ व २७ जनवरी २०२४ को छुट्टी।
Budaun classes 1 to 8 24 and 27 January 2024 holiday
```

Use the structured fields for other wording. Unmatched local files need Tesseract on PATH with hin and eng language data. Use a one-page PDF, PNG or JPEG up to 2.5 MB. OCR may be wrong. Only use public material without personal details. Neither transcribed text nor uploaded bytes enter the publication record.

## How decisions work

```mermaid
flowchart TD
  A["Draft or transcription"] --> C["Class and date comparison"]
  B["Reviewed district clauses"] --> C
  C --> D["Cedar approval decision"]
  E["Reviewer and revision"] --> D
  D -->|Deny| F["Explain and revise"]
  D -->|Allow| G["Conditional write"]
  G -->|Conflict| F
  G -->|Success| H["Versioned school schedule"]
  B --> I["Family answers"]
  H --> I
```

- The checker compares one order at a time. Missing dates, district mismatches, overlapping archive entries and separate council provisions block affected claims. A supported subset can be inspected. Publication requires the full reviewed holiday scope.
- The family page displays the archived district rule independently of a school decision. Only an approved schedule can select an option for senior students. If the source hash changes, the previous timetable is withheld.
- The server computes all approval facts. [Cedar](src/review.cedar) checks reviewer role, district, explicit review, exact scope, schedule and freshness. A conditional write protects against a race after that decision.
- Each order and school category has one demo schedule and up to 20 revisions. A real rollout would require school-specific identity, authority validation, supersession review and a current official feed. The prototype has no student directory or messaging integration.

## What runs where

| Component | Evidence |
| --- | --- |
| Cedar via cedarpy, AWS Lambda Powertools and Boto3 | Used in local runs. The same application handles HTTP API payloads. |
| DynamoDB Local | Tested with competing writers and used for the recorded demonstration. SQLite is the simple fallback. |
| Lambda, API Gateway, Cognito, IAM, DynamoDB, S3 and CloudWatch | Defined in [AWS SAM](template.yaml). Handler and storage tested locally with simulated cloud services. Account deployment is pending. |
| Amazon Bedrock and Amazon Polly | Optional document transcription and Hindi audio. SDK requests tested with stubs. Both cloud features default to off. Browser speech depends on available voices. |

## Reproduce the checks

Run `python -m pytest -q`. Without DynamoDB Local the concurrent DynamoDB test skips. For the full suite, download [DynamoDB Local](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.DownloadingAndRunning.html) and run the following in its extracted directory on a trusted machine with Java 17 or later.

```sh
java "-Djava.library.path=./DynamoDBLocal_lib" -jar DynamoDBLocal.jar -sharedDb -inMemory -port 8000 -disableTelemetry
```

In the application shell set `export DDB_LOCAL=http://127.0.0.1:8000` or `$env:DDB_LOCAL="http://127.0.0.1:8000"` in PowerShell. Run the tests again. The suite writes a demo revision. Restart the in-memory database before starting the app for a fresh browser walkthrough.

For the optional browser test, start the app against fresh data. In a second shell run these commands from the repository root.

```sh
python -m pip install playwright
python -m playwright install chromium
python tools/browser_smoke.py
```

The browser test writes two revisions and checks both views at six widths. It also exercises PDF matching if originals/bd24.pdf exists.

## Credits and AI assistance

The source PDFs are government publications linked in the manifest. OpenAI Codex assisted with research, implementation, testing, documentation and demo preparation. The sample forward is synthetic. A deterministic checker and the Cedar policy make the decisions. See the [project write-up](SUBMISSION.md) for scope and limitations.
