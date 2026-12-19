# Engineering decisions

| Decision | Reason and cost |
| --- | --- |
| Preserve phrases such as “24 and 27” | A single inclusive range would invent coverage on two dates. We support both pairs and ranges and refuse unclear messages. |
| Keep transcription separate from publication | OCR can misread grade 1 and produce plausible years. Unverified fields include quoted spans. A reviewer can correct them, with a separate server-side check before publication. |
| Combine one current version with the last 20 revisions | Reading a single item protects siblings from a race. History is bounded and cannot act as a permanent legal archive. |
| Reject a stale write even after successful authorization | A second reviewer can commit while the first is reading. The storage condition is the final arbiter. Only identical retries of the latest successful operation can recover its receipt. |
| Prefer current state for asynchronous delivery | A delayed event can skip an obsolete intermediate schedule. The audit history preserves prior choices. Event handling never opens the approval path. |
| Keep the standalone pilot small | Original PDFs remain on their government hosts. Summaries and the tour work offline. Links need connectivity, and Hindi voice depends on device support. |

## Deferred production work

Obtain an authorized feed and a review process for superseding orders, model real schools and roles, test photo quality across devices, add independent security review, and validate transport data with a responsible authority. The product cannot currently certify that a school is open, that a bus will run, or that a new order is genuine.
