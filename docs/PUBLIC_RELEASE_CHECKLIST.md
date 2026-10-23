# Synthetic-only publication rules

Public assets must be independently generated synthetic data. Removing names, hashing identifiers, pseudonymizing records, rounding figures or publishing aggregates does not turn company data into synthetic data.

The only public data generator is `scripts/generate_synthetic_demo.py`. Its seed and invented distributions are documented in source; it never reads private inputs or fits distributions to company data. Public JSON must match the synthetic manifest. Show a clear synthetic notice in the UI and any future screenshots or PDFs.

Keep source workbooks, databases, private dashboards, detailed findings, company aggregates, analyses, audit evidence, historical visuals and private resume evidence out of Git publication. Ignore rules do not remove files already tracked by Git.

Before any future publication:

1. Generate the sample and verify its arithmetic checks and provenance hashes.
2. Build the dashboard and inspect the persistent synthetic notice.
3. Review the exact staged file list and content, including images, PDFs, HTML, JSON, notebooks, caches, metadata and filenames.
4. Ensure private paths and files are untracked and ignored; preserve local originals privately.
5. Audit repository history and remote artifacts separately. A safe working tree does not erase prior commits or remote copies.

This local cleanup does not commit, push, rewrite history or change repository visibility.
