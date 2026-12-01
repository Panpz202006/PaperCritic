# Architecture

The CLI parses arguments and delegates to `orchestration.workflow`. Ingestion reads manuscript anchors and supplementary evidence. The review orchestrator builds the paper profile, dispatches specialist reviews, and consolidates findings in the meta-review.

`core` defines configuration and data contracts. `providers` executes model requests, while `storage` handles cached JSON and source fingerprints. `verification` checks evidence and compilation. `planning` validates experimental milestones. `annotation` creates review copies and `reporting` writes and publishes the artifacts. Package resources supply the common reviewer instructions and TeX markup.
