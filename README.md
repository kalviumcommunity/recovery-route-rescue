# Restore Data and Prove Automatic Failover

StudyShelf has two local application replicas, but failover configuration does not meet its routing contract. Recovery configuration also selects stale backup and lacks complete integrity verification. Repair both controls and prove local recovery against fixed predeclared targets.

Module 5 only (LU 5.7, 5.8). Local, free, no cloud account or credentials.

## Before 30-minute timer

Fork https://github.com/kalviumcommunity/recovery-route-rescue and clone your fork. Python 3.9+ standard library, terminal, editor and PDF/screenshot tool must already work. No package install. Run commands from repository root. Resolve unrelated environment failures before starting timer. Failover drill binds ephemeral localhost ports and terminates only processes it creates. Windows may use `python` instead of `python3`.

Before timing, verify Python and ability to bind ephemeral localhost port. Close only probe socket:

```bash
python3 -c 'import sys,json,socket; assert sys.version_info >= (3,9); s=socket.socket(); s.bind(("127.0.0.1",0)); s.close(); print("PREFLIGHT OK")'
```

## Application/evidence contract

Runtime contract: primary app1, survivor app2, health endpoint /health, health-check interval_seconds=0.1. Process addresses resolve to automatically assigned 127.0.0.1 ports. The protected helper starts two real Python HTTP app processes and one stable HTTP proxy, then terminates app1. Do not manually restart app1 or change client URL. Five consecutive survivor successes with exact acknowledged notes establish stable recovery; observe for five seconds and reset the stable window after any later error. Failover RTO target=10 seconds from failure-command start; RPO target=0 acknowledged-note loss. These targets are declared here BEFORE testing.

Backup contract: backup-new.json captured at 10:00:00Z contains s1/s2/s3; backup-old.json at 09:55:00Z contains s1 only. Supplied failure timestamp=10:00:00Z. Latest acknowledged notes and expected contents are in fixtures/acknowledged.json. Choose fixtures/backup-new.json, destination scratch/restored.json, expected_ids s1/s2/s3 in that order, verify_contents true. Source backups remain untouched. Restore RTO target=10 seconds from restore operation start; RPO target=0 seconds of acknowledged-note loss for supplied failure/data timestamps.

Two different checks: live app-process failover and offline snapshot restore. Failover uses preseeded identical read-only data; it does NOT implement shared persistent storage or database replication. Restore measures file restoration only, not full service rebuild. Neither proves disk/node/region failure survival or regional DR. Evidence JSON stores measured results; do not edit it. Dynamic ports and exact measured times can vary.

## Exactly three task groups

1. Repair failover configuration — 4 configuration lines — 6 marks. Correct four routing/health settings. Run actual process failure drill and retain any transient errors. Prove unchanged client URL, app1 down, app2 alive, exact note contents and stable recovery. Do not treat first HTTP 200 alone as proof.

2. Repair restore selection — 4 configuration lines — 7 marks. Correct four settings: snapshot, scratch destination, all expected IDs, exact-content verification. Run restore; show timestamp, restored IDs, exact comparison and measured restore time. Never alter source backups or acknowledged baseline.

3. Validate recovery promises — 5 written lines — 7 marks. Read both evidence JSON files. Replace five lines: failover and restore RTO target/results with units; RPO target/result and data-loss bounds; exact integrity comparison; target/result verdict; explicit scope limits. Copy actual measured times from your own run, not reference solution.

## Commands (complete in order)

```bash
python3 check.py failover
python3 check.py restore
python3 -m json.tool evidence/failover-result.json
python3 -m json.tool evidence/restore-result.json
```

Permitted edits: **ops/failover.json, ops/restore.json, recovery-review.md**. Do not change check.py, support.py, drill.py, fixtures, generated evidence or targets. Tasks are independently callable; Task 1 repair is needed for Q2 trace, but written analysis may be drafted from supplied evidence. Report commands may run successfully even when written drafts are wrong: a PASS line validates only runtime/configuration, NEVER correctness of prose. Written answers are manually graded against evidence, not exact keywords.

Each task is one fault/incomplete-analysis group, not necessarily one bad line. Three-to-five meaningful content lines per task; existing scaffolding supplied. Braces/blank lines/comments and editor wrapping do not count. No artificial line padding. Normal JSON pretty-printing may expand formatting without increasing task scope.

## Submission

One PDF, three labelled task sections, fork URL as text, readable real command output and corrected diff/file, requested 3–5-line analysis (PDF text or editor screenshot). Show failing configuration output before repair and passing output after for code/config tasks; written tasks show supplied source evidence and corrected analysis. Minimum one real screenshot per task; combine related evidence if readable or use extra screenshots. No PR/video/ZIP required. Commit corrections to your own fork; evaluator grades PDF, not private account access. Suggested 5 minutes diagnosis, 18 minutes repair/analysis, 7 minutes verification/PDF. Never fabricate results or include secrets. Checker success does not replace written reasoning or screenshot proof.

Protected sources are starter implementation of previously taught operations concepts, not new Python algorithms students must implement. Keep worked solutions outside this broken starter.
