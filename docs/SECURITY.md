# Data and authority

| Boundary | Controls | Residual risk |
| --- | --- | --- |
| Family lookup | Grades, date and school category travel in a request. No student names or phone numbers required. The app does not save a student profile. | Family links encode choices in the fragment. Saved text and clipboard content remain on the device. |
| PDF identification | Family-side matching uses the browser's SHA-256 function on a local file. | A re-scan can differ. A genuine file can be outdated. |
| Staff OCR | Use public pages only. Limit uploads to 2.5 MB. Local Tesseract runs with a timeout and image bounds. Optional AWS readers receive uploaded bytes. | The application does not guarantee provider retention settings. Never upload personal records. Production OCR needs process isolation, malware screening and tighter request quotas. |
| Reviewer | The gateway checks Cognito tokens. The application checks reviewer status, district and Cedar. Audit records use a pseudonymous reviewer reference. | Keep the local demo private. Its roles are simulated. A compromised reviewer still needs operational incident response. |
| Storage | Private encrypted versioned S3, TLS policy, DynamoDB conditional writes and seven-day application logs. Public API responses omit actor and receipt data. | Candidate snapshots can outlive failed writes. Review lifecycle settings, role permissions and archives before deployment. |
| Study | Voluntary local export only. The aggregator validates the schema, session ID and sequence, and rejects extra fields. | IDs identify a session, not a unique human. Keep exports private and delete them after agreed use. |

Run the sandbox with a limited role. Keep credential files, local databases, downloaded source documents, responses, tokens and real school data out of Git. Rotate exposed credentials immediately and use synthetic data in reports.
