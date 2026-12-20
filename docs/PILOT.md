# Six decisions per adult

Recruit ten parents, three teachers and one school administrator who agree to a short voluntary test. Ask adults only. Use one fresh session per person, preferably on their own phone. Explain that every example is historical. Let them choose English or Hindi and open **Try the timed study**. Run it before discussing the correct answers. Assign sequences A, B, C, D in rotation within each role.

Each person gets three plain-language summaries and three family cards. Each condition includes one junior holiday, one uncovered date and one senior class. The summaries paraphrase the notices. Both conditions assume a regular school. This tests presentation and comprehension, excluding source discovery, setup and OCR. Timing starts when each question is rendered and ends at the answer click. Pause between tasks only. Record interruptions separately. Avoid prompting.

The browser keeps role, language, sequence, a random session ID, question numbers, answers and elapsed milliseconds in memory, with optional ratings and reuse intent in version 2. The participant may quit or download the JSON. No responses go to the app server. Obtain permission before taking an export. Keep files private outside Git, avoid shared folders, and delete after reporting aggregates. Closing the study removes in-memory data. It cannot remove downloaded files.

Run `python tools/study.py /private/folder/ksh-study-*.json` from a shell that expands wildcards. Reject incomplete and duplicate session IDs. Check each participant contributed only once. The tool cannot identify repeat participants with fresh IDs.

Report participant counts and decision counts separately. Compare median response time, mistakes including unsure answers, false holiday claims and uncertainty by condition. A "not confirmed" answer means that this document alone grants no holiday for the class and date. It says nothing about whether school opened. Report small sample limitations, language and recruitment bias. Do not generalize to emergency decisions or claim real-world time savings.

## Separate engineering benchmark

Run `python tools/local_aws.py --ddb-dir /path/to/dynamodb-local --mode benchmark` to create an isolated in-memory database, start the loopback demo, measure it and tear it down. Five warmups precede 1,000 two-child requests from four workers. Each response is checked for the expected Class 6 holiday and Class 10 choice before counting it.

The December 20 release run returned 1,000 correct pairs, median 6.34 ms and p95 9.97 ms (maximum 29.11 ms). These are warm loopback HTTP timings for one archived order. They exclude mobile network latency, Lambda cold starts and user reading time. They cannot establish deployed performance or human impact.
