# Demo cost model

Use the [AWS calculator](https://calculator.aws/) for the active account and region. These are workload estimates. No live account bill was observed.

For 1,000 warm household checks with already-loaded assets, the service expects 1,000 HTTP API calls, 1,000 Lambda invocations and 1,000 strongly consistent DynamoDB reads. If each invocation takes 100 ms at 512 MB, this is 50 GB-seconds. At the [published Lambda request example](https://aws.amazon.com/lambda/pricing/) of $0.20 per million, the request component alone would be $0.0002 before credits. Compute, [API Gateway](https://aws.amazon.com/api-gateway/pricing/), [DynamoDB](https://aws.amazon.com/dynamodb/pricing/on-demand/), logs and transfer are additional. The 100 ms is an assumption. Do not use local p95 as Lambda billed duration.

Each write attempts a consistent read, private snapshot and conditional update. Exact retries skip the second snapshot when the first approval is already visible. If enabled, each revision may add stream processing, pipe requests, queue operations, Lambda worker processing, a current-state read and ledger writes. Queue retries, polling, staff refreshes and logging can dominate a small demo.

Leave delivery, Bedrock, Textract and Polly off unless needed. Set budget alerts, monitor usage and tear down the stack after the demonstration. Request throttles are not a spending limit. The local edition has no AWS service calls when run with the supplied local settings.
