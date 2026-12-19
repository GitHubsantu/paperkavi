# Delivery gates

A checkpoint requires working code, passing applicable tests, accurate docs, staged review, a commit and verified push. Record external qualification separately.

|Phase|State|Exit evidence|
|---|---|---|
|0 Foundation|Verified and pushed|Startup, empty migration and health, CI definition, responsive status and rendered brand|
|1 Orders|Verified and pushed|Owner setup/auth, services and rates, private uploads and preview, quotes, order/approval/tracking, walk-in and manual payments. Browser and abuse tests|
|2 Print queue|Verified and pushed, hardware pending|C# build, fake capability and lifecycle tests, sheet/copy accounting, crash, lease and duplicate tests. Separate device checklist|
|3 Editing|Pushed, real converter qualification pending|Immutable versions, conversion isolation, crop, page operations, scan, OCR and ID fixtures|
|4 Photo|Pushed, portrait qualification pending|Physical layout and manual fallback, consented local models with provenance and CPU tests|
|5 Payments|Pushed, automated checks passed, merchant testing pending|Mock and sandbox signatures, mismatch, replay, delayed events, refunds and crash recovery|
|6 Edge|Pushed, local checks passed, deployment pending|Worker tests, ingress isolation, offline and recovery simulation, Windows startup instructions|
|7 Operations|Pushed, core checks passed, language review pending|Staff permissions, reconciled reporting, inventory, receipts, i18n and accessibility checks|
|8 Release|Pushed, development bundle tested, release withheld|Installer, backup restore, update rollback, measurements, guides, licences and qualification record|
