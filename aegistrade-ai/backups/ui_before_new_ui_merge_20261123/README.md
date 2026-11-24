# UI rollback backup — 23 November 2026

This directory contains the target project's `app/ui.py` and
`app/live_progress.py` immediately before merging the NEW_UI_Project versions.

Restore from the repository root with:

```bash
cp backups/ui_before_new_ui_merge_20261123/app/ui.py app/ui.py
cp backups/ui_before_new_ui_merge_20261123/app/live_progress.py app/live_progress.py
```

Restart Streamlit after restoration. Saved runs, ledgers, checkpoints, RAG data
and environment configuration are unaffected.
