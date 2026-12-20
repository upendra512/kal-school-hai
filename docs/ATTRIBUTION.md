# Sources, tools and attribution

This page distinguishes the source material, software executed locally, simulated service contracts and cloud resources defined but not deployed. Versions below describe the verified December 20, 2026 environment (not a claim that these are currently the latest releases).

## Historical public documents

- The four Uttar Pradesh district notices are linked directly, with archived byte digests and reviewed scopes, in [orders.json](../src/orders.json).
- The 23 school calendars and three regional calendars are linked individually, with source URLs, page references, dates, scope and SHA-256, in [calendars.json](../src/calendars.json).
- The originals are not checked into Git. [fetch.py](../tools/fetch.py) retrieves public PDFs and checks them against the recorded digests. The project uses short, attributed evidence excerpts and independently structured dates/classes—not a claim to own the underlying notices or to redistribute the source documents without restriction.
- A matching SHA-256 identifies archived bytes; it is not official authentication, present-day legal validity, or proof that no later order exists. Demo school choices and misleading forwarded messages are fictional.

## Software used in the verified local build

| Software | Verified version | Role | Upstream license / source |
| --- | --- | --- | --- |
| [Cedar](https://github.com/cedar-policy/cedar), via [cedarpy](https://pypi.org/project/cedarpy/) | cedarpy 4.12.2 | Real policy evaluation of reviewer and scope facts | Apache-2.0 |
| [Boto3](https://github.com/boto/boto3) / [Botocore](https://github.com/boto/botocore) | 1.45.3 / 1.45.5 | AWS SDK conditional writes, consistent reads and service contracts | Apache-2.0 |
| [Powertools for AWS Lambda (Python)](https://github.com/aws-powertools/powertools-lambda-python) | 3.42.1 | Structured request and review logging | MIT |
| [DynamoDB Local](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.html) | 1.25.1 | Actual local database emulator, not a hosted AWS service | AWS-distributed vendor software; follow AWS's terms, not represented as open source |
| [pytest](https://github.com/pytest-dev/pytest) | 9.2.0 | Regression tests | MIT |
| [Moto](https://github.com/getmoto/moto) | 5.2.7 | Simulated AWS service behavior | Apache-2.0 |
| [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) | 5.15.2 | PDF rendering for local field inspection | BSD-3-Clause, Apache-2.0 and bundled dependency notices |
| [Pillow](https://github.com/python-pillow/Pillow) | 13.0.0 | Image normalization for local inspection/evaluation | MIT-CMU |
| [Playwright](https://github.com/microsoft/playwright-python) | 1.62.0 | Browser and responsive-layout verification | Apache-2.0 |
| [Tesseract](https://github.com/tesseract-ocr/tesseract) | External optional executable | Local OCR; fails safely when unavailable | Apache-2.0 |
| [cfn-lint](https://github.com/aws-cloudformation/cfn-lint), [AWS SAM](https://github.com/aws/serverless-application-model) | cfn-lint 1.64.0; SAM transform in template | Cloud template validation and packaging specification | Upstream license notices |

The project uses standard browser/system fonts in the app and its SVG architecture diagram. Python dependencies are installed from [requirements](../requirements-dev.txt), with browser and lint tools pinned in [requirements-verify.txt](../requirements-verify.txt), not vendored into this Git repository. A deployment package that contains dependency binaries retains their upstream distribution notices. For bundled/transitive packages, refer to the original distributions' license files. This attribution describes those dependencies; it does not grant a license on the project's own code.

## Managed AWS service status

[The AWS SAM template](../template.yaml) defines API Gateway, Lambda, Cognito, IAM, DynamoDB, private S3 and CloudWatch. Optional EventBridge Pipes, SQS and the internal ledger worker are disabled by default, as are Textract, Bedrock and Polly. Template validation, local emulator verification and SDK stub tests are not live AWS usage. No managed service was provisioned for this release. See the [architecture](ARCHITECTURE.md) and [release evidence](RELEASE.md).

## AI-assisted development

OpenAI Codex and ChatGPT assisted the solo participant with research, architecture, code, tests, documentation, the diagram and demo production. The submitted demo uses synthetic narration. No claim is made that an AI-generated explanation independently verifies a government notice or replaces human review. All approval facts are computed by the server against the reviewed archive. No synthetic test session is counted as a human participant.
