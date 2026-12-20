# From a forwarded message to a family decision

Parents ask two different questions. Which dates did the district actually cover? Has the school chosen a timetable for senior classes? We keep those answers separate. The four district orders are historical. Each school category uses a single example timetable per order. A real deployment across multiple schools would need an independent school identifier in the authorization policy, record key and notification scope.

[Open the full architecture diagram](architecture.svg)

![Kal School Hai architecture diagram: verified local draft verification, Cedar publication checks, and strongly consistent family reads; separate, not-deployed AWS SAM stack.](architecture.svg)

## Follow the verified local path

1. A school desk submits a draft or a manually reviewed extraction. The server compares the proposed district, grades, school category and dates to the pinned archive, independently of the browser.
2. Cedar checks the simulated reviewer's district, explicit review, exact scope, permitted senior timetable, source digest and expected revision. A failed policy returns 403; stale revision/source returns 409.
3. With approval, Boto3 uses a conditional `PutItem` against DynamoDB Local. A race is rejected rather than silently overwriting the winning revision. An identical immediate retry can recover its existing receipt.
4. The family endpoint reads the schedule once with `ConsistentRead=True`, then applies the pinned clause to both siblings. An unknown date stays unknown. The archived district clause does not depend on any school revision.
5. Lambda Powertools logs bounded request and review facts. The portable offline HTML reads its packaged archive independently, cannot access a live revision or approve a notice.

## Follow the planned cloud path (not deployed)

The SAM template routes public browser traffic through API Gateway; staff review routes additionally require a valid Cognito token. The Lambda handler uses the same rules and Cedar policy. Before a conditional DynamoDB publication, it writes a candidate decision snapshot to private S3; that object alone is not a committed schedule. DynamoDB stays authoritative and the family endpoint uses a consistent read. IAM limits resource access; CloudWatch receives bounded logs.

With the optional internal delivery feature enabled, a DynamoDB keys-only stream passes through EventBridge Pipes and encrypted SQS to a Lambda worker. The worker re-reads the authoritative revision and conditionally advances a private, monotonic checkpoint. Repeated failures enter a dead-letter queue. No family messages are sent. Optional Textract, Bedrock and Polly integrations default off and have SDK-contract tests, not live invocation results.

**Evidence boundary:** only the local path above was exercised end-to-end with DynamoDB Local. The cloud resource definitions were linted and the packaged Lambda imports were smoke-tested; selected managed-service behaviors were tested using Moto and SDK stubs. Cloud activation and deployment remain pending. See [release evidence](RELEASE.md), [deployment instructions](DEPLOY.md) and [dependency attribution](ATTRIBUTION.md).


## Runtime boundaries

* The portable HTML is a static replay with the directory compiled by Python. The guided correction is a labeled simulation. It has no credentials, publication rights or update feed.
* The loopback server uses the same rules and Cedar policy, demo identities, Tesseract and SQLite or DynamoDB Local. It never provisions cloud resources. The launcher uses an isolated in-memory DynamoDB Local instance; shared AWS Lambda Powertools request logging emits only allowlisted route names, status and elapsed time. The actual Cedar decision is shared by both runtime paths.
* The SAM stack routes HTTPS through API Gateway to Lambda. Cognito protects staff extraction, review and audit. S3 holds candidate decision snapshots only. CloudWatch gets bounded route names, timing, status and approval checks.
* Optional cloud features default off. The SQS worker reads a key, retrieves the authoritative schedule and advances the ledger only when the revision increases. The ledger is an internal delivery checkpoint. No parent is contacted.

## Read and write invariants

1. A full PDF byte match identifies a pinned document. Only a human-reviewed manifest gives it scope. A document hash says nothing about whether it is still in force.
2. The server reconstructs the class-by-date matrix. A missing day is unknown. Any overlap or unresolved council-school exception blocks publication for that scope.
3. Cedar authorizes the current district reviewer. In the proposed cloud deployment only, an S3 candidate snapshot precedes the conditional database operation. Only the latter commits the schedule. A failed competitor may leave an unused object.
4. Both siblings on a district order use one strongly consistent read. The app checks the source digest again before applying a timetable. A withdrawal restores the underlying district rule.
5. The two-school calendar comparison reads only the two scoped calendars. School dates never become district rules.
