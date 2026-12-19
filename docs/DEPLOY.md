# Deploy the historical replay on AWS

This guide targets a short-lived sandbox. The Lambda package and SAM template have been tested locally. Live identity, routing, costs and permissions still require an AWS account check. Builder Center student verification alone does not provide AWS deployment credentials.

## Packaged deployment

Use the account's activated sandbox with a limited deployment role. Keep the public demo restricted to fictional schedules. Python 3.9 or newer can run the outer archive. The first command verifies its contents locally. Internal checksums detect corruption, so also obtain the archive from a trusted source. The second command requires AWS CLI v2 and the SAM CLI. It shows the account and region, asks before packaging, then presents a change set. Packaging may create an artifact bucket before the change set is approved. CloudShell users can omit the profile flag to use their active credentials.

```sh
python3 Kal_School_Hai_Release.zip
python3 Kal_School_Hai_Release.zip --deploy --profile upendra512
```

The default region is us-east-1. The helper refuses root identities. Keep Bedrock and Polly disabled until access, quotas and cost controls have been reviewed. If CloudFormation reports OptInRequired or S3 returns NotSignedUp, resolve service activation first. Do not paste credentials into an issue or chat.

## 1. Choose the account

Use an approved AWS CLI profile with temporary credentials, AWS CLI v2 and the SAM CLI. The examples use the profile `upendra512` and Northern Virginia. Replace the profile name if needed. Keep account credentials out of source control and chat. Check the returned account and role before deployment.

```sh
aws sts get-caller-identity --profile upendra512
```

The deploying role needs permission to package and provision the stack, including IAM role creation and passing that role to Lambda. Review the generated changes and any account restrictions. API traffic, storage, compute and logs can incur charges. Set budget alerts first. Throttling limits requests per second and does not cap total spend.

## 2. Choose a build

**From the repository**, run from the root with Docker available. Use the Linux build image to package the native Cedar dependency.

```sh
sam validate --lint --region us-east-1 --profile upendra512
sam build --use-container
sam deploy --guided --template-file .aws-sam/build/template.yaml --stack-name kal-school-hai-demo --region us-east-1 --profile upendra512
```

**From the prebuilt AWS release**, extract the outer ZIP and keep lambda.zip intact next to template.yaml. The inner ZIP includes the Linux x86-64 Python 3.12 dependencies, static assets and application. Verify the checksums in SHA256SUMS before use. Run the following command in the extracted directory. This route skips Docker and sam build.

```sh
sam deploy --guided --template-file template.yaml --stack-name kal-school-hai-demo --region us-east-1 --profile upendra512
```

Keep ModelId empty and EnableSpeech false for the initial deployment. Use change-set confirmation and inspect the proposed IAM permissions. The website, parser, comparisons and family reads are intentionally public. Staff review and file extraction must require the Cognito JWT authorizer. Do not expose the local demo server. Keep generated SAM config private.

## 3. Provision a demo reviewer

Use the stack outputs URL, Pool and SourceBucket. The Pool value is the Cognito user pool ID. Use a fresh demo username and a unique password that meets the pool policy. The helper uses the virtual environment with Boto3 installed. In the prebuilt release the helper is also under tools. Install Boto3 separately if needed.

```sh
python tools/reviewer.py --profile upendra512 --pool POOL_ID --district Budaun --username budaun-review
```

This creates one user with the two custom claims and suppresses invitations. It requires Cognito AdminCreateUser and AdminSetUserPassword permissions. It never changes an existing username. If password setup fails after creation, finish setting the password in Cognito. Use a second account with the district "Kanpur Nagar" to demonstrate district isolation. The public client cannot write the reviewer or district claims. ID tokens are kept in page memory. Signing out clears local state. Tokens already issued may remain valid until expiry.

## 4. Verify the live stack before sharing

1. Open the HTTPS URL. Check /api/boot for local=false, storage=DynamoDB and the expected region. Open /staff and confirm the page shows no demo role switcher.
2. Anonymous JSON POSTs to /api/review and /api/extract should return HTTP 401 at the gateway. A signed-in Budaun reviewer must be denied for Kanpur.
3. In two fresh staff sessions open the same Budaun schedule. Approve the exact dates and classes in one. Expect HTTP 409 on the stale second approval. Check the family page in a private window.
4. Confirm the successful DynamoDB entry points to an encrypted object under snapshots/ in SourceBucket. The bucket holds decision snapshots. The linked government PDFs remain on their original sites. DynamoDB determines the committed state. A losing conditional write can leave an unreferenced snapshot in S3.
5. Check CloudWatch for the review result without raw file data, passwords or student identifiers. The saved Logs Insights query groups the request count and p95 handler time by route and HTTP status. Running queries can incur costs. The template sets seven days of log retention, 30 days for current snapshots and seven days for noncurrent versions.

## 5. Optional paid features

Set ModelId only after confirming regional direct invocation, access, price and support for Bedrock Converse document and image inputs. The role permits a regional foundation model ARN. Cross-region inference profiles need different permissions. An exact PDF digest match bypasses inference. An unmatched staff upload can send the file to Bedrock. Use only public documents. Always review the transcription.

EnableSpeech=true permits Amazon Polly standard Aditi for server-rendered Hindi answers. This route is public. Keep it disabled unless the traffic and spending controls are appropriate. Test Hindi playback and fallback on the presentation device.

### Optional readers and revision delivery

EnableTextract=true adds a separate, explicit English document reader in the reviewer upload dialog. It uses DetectDocumentText for a public one-page upload. The app flags handwriting and line or word confidence below 90 for manual handling. This threshold is an engineering choice, not calibrated certainty. For Hindi use the local language packs or a supported model after testing. The default stack enables no paid media options.

EnableDelivery=true adds DynamoDB Streams with KEYS_ONLY, EventBridge Pipes, an encrypted SQS queue and dead-letter queue, a separate Lambda consumer with partial batch responses and a private DynamoDB ledger. The ledger stores a schedule key, mode, version, approval time and source pin. It never sends messages. Without this option the school review flow uses only the primary schedule table. Use SAM parameter overrides with the extracted template for optional features.

For a live smoke test, publish an example and wait for **Review history** to report the matching internal ledger revision. Withdraw the schedule and confirm a larger version on both family and staff screens. Inspect the FailedRevisionQueue output before cleanup. Do not replay stale entries into a changed source without investigation. The tests simulate SQS and DynamoDB using Moto. Live event routing, IAM policy behavior and retry timing remain unverified.

## 6. Cleanup

Record any evidence needed before removal. Deleting the stack removes demo schedules and staff identities. A versioned S3 bucket must be emptied, including versions and delete markers, before CloudFormation can remove it. Review the exact stack-owned bucket first. Never empty a shared deployment bucket. After confirming cleanup, use the interactive command and check for retained resources and remaining deployment artifacts.

```sh
sam delete --stack-name kal-school-hai-demo --region us-east-1 --profile upendra512
```


## Rebuild the optional prepackaged archive

Use an empty dependency target in a clean Linux x86_64 Python 3.12 environment. Keep the dependencies and build output outside the repository. Only pass a trusted dependency directory. The outer ZIP includes the template, a ZIP of the Lambda code and dependencies, the reviewer helper, this guide, the launcher and a checksum manifest.

```sh
python3.12 -m pip install -r src/requirements.txt --target ../ksh-deps
python3.12 tools/release.py ../ksh-deps ../Kal_School_Hai_Release.zip
python3.12 ../Kal_School_Hai_Release.zip
```
