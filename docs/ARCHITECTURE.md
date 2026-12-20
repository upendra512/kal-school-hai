# From a forwarded message to a family decision

Parents ask two different questions. Which dates did the district actually cover? Has the school chosen a timetable for senior classes? We keep those answers separate. The four district orders are historical. Each school category uses a single example timetable per order. A real deployment across multiple schools would need an independent school identifier in the authorization policy, record key and notification scope.

```mermaid
flowchart TD
    A["Public notice or paste"] --> B["Unverified field inspection"]
    B --> C["Class and date comparison"]
    D["Reviewed district manifest"] --> C
    C --> E["District reviewer and Cedar"]
    E -->|Deny| B
    E -->|Allow| F["Private S3 candidate snapshot"]
    F --> G["DynamoDB conditional write"]
    G -->|Conflict| H["Reload and review"]
    G -->|Committed| I["Consistent household read"]
    D --> I
    I --> J["Two child-specific answers"]
    G -->|Optional stream| K["EventBridge Pipes"]
    K --> L["Encrypted SQS"]
    L --> M["Lambda checks current revision"]
    M --> N["Private bulletin ledger"]
    M -->|Repeated failure| O["Dead-letter queue"]
```

## Runtime boundaries

* The portable HTML is a static replay with the directory compiled by Python. The guided correction is a labeled simulation. It has no credentials, publication rights or update feed.
* The loopback server uses the same rules and Cedar policy, demo identities, Tesseract and SQLite or DynamoDB Local. It never provisions cloud resources. The launcher uses an isolated in-memory DynamoDB Local instance; shared AWS Lambda Powertools request logging emits only allowlisted route names, status and elapsed time. The actual Cedar decision is shared by both runtime paths.
* The SAM stack routes HTTPS through API Gateway to Lambda. Cognito protects staff extraction, review and audit. S3 holds candidate decision snapshots only. CloudWatch gets bounded route names, timing, status and approval checks.
* Optional cloud features default off. The SQS worker reads a key, retrieves the authoritative schedule and advances the ledger only when the revision increases. The ledger is an internal delivery checkpoint. No parent is contacted.

## Read and write invariants

1. A full PDF byte match identifies a pinned document. Only a human-reviewed manifest gives it scope. A document hash says nothing about whether it is still in force.
2. The server reconstructs the class-by-date matrix. A missing day is unknown. Any overlap or unresolved council-school exception blocks publication for that scope.
3. Cedar authorizes the current district reviewer. An S3 write precedes the conditional database operation. Only the latter commits the schedule. A failed competitor may leave an unused object.
4. Both siblings on a district order use one strongly consistent read. The app checks the source digest again before applying a timetable. A withdrawal restores the underlying district rule.
5. The two-school calendar comparison reads only the two scoped calendars. School dates never become district rules.
