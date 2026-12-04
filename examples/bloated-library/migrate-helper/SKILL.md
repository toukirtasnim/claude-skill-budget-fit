---
name: migrate-helper
description: Review this database migration for reversibility, data loss, and lock time, and say exactly what happens if it fails halfway. Check that the migration can roll back cleanly, and that the rollback has been tried on a copy of production data. Look for the migration that rewrites a large table without batching: it will lock the table for the whole run. Verify that the migration adds no NOT NULL column without a default to a table that already has rows. Confirm that the old code works with the new schema and the new code works with the old schema, during the deploy. Check that the migration is backwards compatible for at least one release, so a rollback stays possible. Estimate the runtime on production data volumes, and say when the migration should run. Check that the migration is tested on a copy of production data, not on empty tables. Confirm that the migration has a named owner for the deploy.
---

Review this migration for reversibility, data loss, and lock time.
