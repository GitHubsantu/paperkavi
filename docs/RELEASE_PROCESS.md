# Checkpoint and release policy

Check origin and branch, run TESTING and phase-specific checks, review working and staged diffs including untracked paths and lockfile hosts. Update handoff and changes, commit, push and compare git rev-parse HEAD with git ls-remote origin refs/heads/main. Check CI and record outstanding external checks. No force pushes.

Release requires reproducible clean install, SBOM and licence review, measured limits, security review, backup restore rehearsal, rollback test, operator guides and explicit qualification results. Restore the matched application and database snapshot on failed upgrade, isolate external side effects and reconcile first. Tags, live deployment and publication require authorization.

## Private development build, 2026-12-19

- Verified on the development PC with Windows 11, Python 3.12 and .NET 10. Built the ZIP, installed the base environment without development dependencies using cached packages, migrated empty storage and checked start, readiness, retention timer and stop under the same user. Generated a local CycloneDX Python inventory. CI checks package assembly and dependency scans.
- Rehearsed SQLite migration up and down on empty storage, synthetic backup, fresh restore, damaged snapshot refusal and queue isolation. Before a real upgrade rehearse use of the prior build and a populated matching snapshot on separate hardware.
- Automated regressions include guest and staff access, uploads, document transformations, measured PDF layout, photo tools, payment reconciliation, queue crash states, local edge and browser flows. See PROGRESS.md and TESTING.md for exact results. Review KNOWN_ISSUES.md before selecting a pilot.
- Outstanding approvals and qualification include physical devices and print scaling, representative consented portraits, converters and language packs, provider test accounts and callbacks, public domain and tunnel interruption drills. See PRINTING.md, PAYMENTS.md and CLOUDFLARE.md. Do not permit live orders before a security review of parser isolation, network and disk permissions, owner review of terms, accessible translations, protected backup rotation and licence signoff.
- This build is unsigned and unpublished. No tag, installer registration, service registration, payment, deployment or physical printing is part of this checkpoint.

After Phase 8 the counter update introduced schema 0007. The local upgrade rehearsal used an installed 0006 build and a synthetic shop. A copy migrated to 0007 with shop identity preserved and dispatch paused. A separate restore with the original build passed integrity at 0006. This covers a local rollback rehearsal. Recheck on a representative isolated machine before deployment.
