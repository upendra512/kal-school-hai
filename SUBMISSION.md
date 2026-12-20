# Kal School Hai? · One family, two timetables

**Winter Hacks 2026** · [Project repository](https://github.com/upendra512/kal-school-hai)

## The problem

A forwarded message says every class has a holiday from 24 to 27 January. A parent has two children. Can both stay home?

The [Budaun order issued 23 January 2024](https://cdn.s3waas.gov.in/s36c9882bbac1c7093bd25041881277658/uploads/2024/01/2024012337.pdf) names the 24th and 27th for classes 1–8. For older students it allows online teaching or classes within a time window. Two small edits to the dates and grades change what the family should do. The forward in this demo is an invented example.

## What we built

Kal School Hai? turns a draft into a grid with one question per cell. Does the cited order grant this class a holiday on this date? Just 16 of the 48 cells in the example have support. A school reviewer can inspect the evidence, correct the draft and choose a permitted senior timetable. Unsupported claims cannot be published. An omitted date remains unknown.

A parent opens one link to see both children's answers in Hindi and English. When the demo school changes its timetable, the shared family link checks for changes automatically. A second reviewer who missed the correction cannot silently overwrite it. No child names or phone numbers are required.

The replay covers [four historical orders](src/orders.json) from two districts. A separate set of [26 winter calendars](src/calendars.json) shows why school and regional boundaries matter. The offline edition matches a PDF locally, explains the decision and lets a family test a sample forward without signing in. A Kanpur example shows a real five-day range and an exception for council schools. This is a prototype for reviewing public notices. It does not issue current school advice.

## How AWS contributed

Cedar evaluates each publication request on the server. Its policy requires an authorized district reviewer, explicit review, the complete holiday scope, a permitted schedule and a current revision. Boto3 writes approved changes to DynamoDB Local with a condition that rejects competing updates. AWS Lambda Powertools records request status, timing and decision checks in both local and Lambda handlers without recording message text or uploaded files.

A single consistent read gives siblings the same revision. We tested the demo with simulated staff and a real DynamoDB Local database. A fresh-account-free launcher runs 15 integration scenarios and independently reads the committed record. The AWS SAM template defines a Lambda and API Gateway deployment with Cognito staff access, DynamoDB, private S3 decision snapshots, IAM and CloudWatch. Textract, Bedrock and Polly have SDK contract tests. An optional DynamoDB stream feeds EventBridge Pipes and SQS. We simulated the consumer with duplicate, delayed and malformed messages. Only the newest committed revision can advance its private ledger. The cloud deployment and live model calls remain unverified.

## What we tested at the submitted demo baseline

The submitted demo and these baseline results are preserved. The repository has a separate [pre-deadline final verification report](docs/FINAL_CHECKS.md) for subsequent hardening and tests.


177 automated tests passed with DynamoDB Local, including competing writes, a changed source hash, overlapping orders, scope errors and missing permissions. The browser walkthroughs checked a stale approval, automatic family updates, Hindi and English, offline PDF matching, connection-loss recovery and six viewport widths. The independent local AWS verification passed all 15 scenarios. One warm [local benchmark](docs/PILOT.md) returned 1,000 correct sibling pairs with 9.97 ms p95 response time. A [small OCR test](evaluation/README.md) recovered exact fields on 18 of 24 generated images. Six Hindi samples needed manual entry. All 30 downloaded source PDFs matched their recorded hashes. Human validation is pending. This release is runnable locally without an AWS account; it is not a live cloud deployment. The 32 flagged cells describe one controlled example. They are not an estimate of real-world accuracy or impact.

## AI disclosure

OpenAI Codex assisted with source research, design, code, tests, documentation and an earlier prototype demo. The system compares reviewed rules with structured claims. Optional OCR or model output is editable input and cannot approve a notice.
