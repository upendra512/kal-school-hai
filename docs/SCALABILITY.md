# Capacity and scaling limits

The [measured run](../benchmarks/household.json) used four workers, five warmups and 1,000 loopback HTTP requests against one unmodified Budaun schedule in DynamoDB Local. The harness checks both child results for every response. It is a regression benchmark on one host. It cannot predict deployed latency, cold starts, traffic bursts or concurrent user capacity.

A shared family view polls every six seconds while visible. A hundred persistent views could issue about 16.7 reads per second before new page loads, above the configured five requests per second default gateway rate. The parent landing page refreshes on input or return to the foreground. The portable demo makes no API calls.

Before a larger rollout, benchmark an isolated cloud stage, measure hot-key contention and actual item sizes, then consider version-aware conditional refresh, jittered backoff and school-specific partition keys. Set load and cost limits first. A cached timetable must always expose its version and freshness. Preserve one shared snapshot for siblings.
