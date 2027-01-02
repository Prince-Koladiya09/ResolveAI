# Local release recovery

The first local release has no previously promoted classifier. The fallback is the disabled intent registration installed by migration 006. An earlier unapproved candidate must stay inactive. Never substitute a similarly named artifact. Keep the signed-off bundle, database, private environment, model files and their checksums in protected storage outside Git.

Use `uv run --locked python -m scripts.rehearse` to test a fresh install and disposable restore from the committed checkout. Install the web dependencies and Playwright Chromium first. The exercise uses generated credentials, a unique Compose project and random loopback ports. It restores a synthetic dump to a new database and verifies a resolved ticket, decision and citation. It removes only the exercise project's volumes. No live data is copied.

Before a real migration, stop writers, back up PostgreSQL with pg_dump custom format and verify the dump by restoring to a different database. Record the current image IDs and archive both the current and previous compatible images. Preserve model files by digest. Check policy and review counts, a sample of historical citations and the migration head. Refuse to resume writes after any mismatch.

For a model incident, pause the worker and verify the active run against the release manifest. With explicit operator authorization, archive only that run in a transaction under the registry advisory lock 784301. Confirm that the disabled intent row exists before committing. Existing predictions remain historical. Restart the worker, request fresh analysis on a synthetic ticket and verify intent is unavailable. Restore service only after checking the exact model digest, its saved validation record and release decision. Do not rerun the test split.

For schema incompatibility, preserve the failing database and restore a verified backup to separate storage. Pair it with the matching prior application and worker images. Rebuild vector data from eligible revisions, check readiness and smoke the isolated instance before any switch. A clean rehearsal cannot establish recovery of untested production data. No AWS resources are involved.
