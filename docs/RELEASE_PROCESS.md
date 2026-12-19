# Checkpoint and release policy

Check origin and branch, run TESTING and phase-specific checks, review working and staged diffs including untracked paths and lockfile hosts. Update handoff and changes, commit, push and compare git rev-parse HEAD with git ls-remote origin refs/heads/main. Check CI and record outstanding external checks. No force pushes.

Release requires reproducible clean install, SBOM and licence review, measured limits, security review, backup restore rehearsal, rollback test, operator guides and explicit qualification results. Restore the matched application and database snapshot on failed upgrade, isolate external side effects and reconcile first. Tags, live deployment and publication require authorization.
