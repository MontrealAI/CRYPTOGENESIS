# Sealed foundation prerelease publisher

This one-shot workflow applies only to the unique **SOVEREIGN Ω Foundation — valueless alpha 1** prerelease bearing tag `sovereign-foundation-v0.1.0-alpha.1`. The canonical source is `08562f88484bd1a6dac7dba82e137e10ca53f17b`. The fourteen release files are committed by a sealed checksum manifest whose own SHA-256 is `a0f5dd9d58d758297e977f3ce747f3ec7b084522a4d1ffd41a0887e3036b1a2d`.

The read-only job checks the original successful main-branch qualification run 46929544353. It verifies the IDs, digests and lengths of four complete upstream GitHub Actions ZIPs, takes the declared public members, reproduces the operator documentation ZIP from the original Git tree and copies four reviewed release records. The separate upload job checks all fifteen resulting files again, then checks any existing draft attachments by exact name, byte length and SHA-256. A mismatch stops the run and leaves the existing attachment for inspection.

The workflow supports two explicit operations on the reserved prerelease.

* **attach** uploads missing verified assets and leaves publication to the owner. The operator can review all fifteen digests in the draft and use the native GitHub UI to publish an immutable prerelease.
* **publish** uses the owner’s verified GitHub immutable-release setting for this draft. The owner checked that setting in the authenticated repository UI before creating the draft. The contents-write job checks the reservation and all fifteen remote asset digests before publication, then immediately verifies the original tag, exact source, all fifteen assets and the prerelease and immutable flags.

The release operator can deliberately push the reviewed one-commit publisher to the reserved branch `publication/sovereign-foundation-08562f8-v2` of the canonical repository. This branch event selects **publish** and checks its direct parent against the original source. Main stays on its existing history. A later manual dispatch is also available if the workflow is reviewed and installed on main. Use one publisher at a time. Supply the existing draft ID when available. Discovery rejects duplicate releases or conflicting uses of the title or tag. GitHub’s observed temporary draft key `untagged-8f878589720a6629ff6f` is accepted only while the exact intended title and source are present, and a publish operation assigns the canonical tag. With an existing Git tag the resolved commit must equal the frozen source. For a tag which GitHub will create at publication, the draft must already specify that exact commit. When the authenticated listing has zero matching releases and the canonical tag and tag lookup are both absent, the workflow creates a single draft using the approved English and French release notes. It rechecks the GitHub-returned numeric ID against a second listing and the exact source before transferring any assets. Giving an explicit missing ID fails closed. A separate unsent browser form and unrelated releases are outside this operation. The publisher preserves attached files and does not move tags or change repository settings. Repeating a successful operation verifies the existing immutable publication.

For a local read-only check, use a clean checkout at the selected foundation commit and an archive directory containing the four upstream ZIP files under their recorded Actions artifact names.

```sh
python3 .github/foundation-publication/foundation.py assemble /path/to/foundation /path/to/source-zips /path/to/new-output
python3 .github/foundation-publication/foundation.py verify /path/to/new-output
python3 -m unittest discover -s .github/foundation-publication -v
```
