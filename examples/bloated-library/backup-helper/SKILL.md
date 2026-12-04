---
name: backup-helper
description: Check the backup for this service: when it last ran, whether it succeeded, and how long a restore would take. Verify that the backup actually contains the data it claims to: restore a single file and compare it. Confirm that backups are stored somewhere a failure of the main system cannot reach. Check that the restore procedure is written down, and that someone other than its author has followed it. Look for data that is not backed up at all: new tables, new buckets, and new config files. Verify that old backups are deleted on schedule, and that the deletion itself is logged. Confirm that the backup encryption keys are stored separately from the backups. Check that the backup schedule matches how much data the team can afford to lose. Confirm that the restore test is run on a schedule, not only after an incident.
---

Check the backup for this service and verify a restore works.
