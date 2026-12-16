---
name: checkpoint
description: MacroPulse local procedure for checkpoint work.
---

# Checkpoint

Establish one isolated, non-deploying upgrade branch from the approved base. Reuse it across all units. Inspect git status, remotes, tracking and deployment rules. Never infer a destination from a public app URL. Confirm the remote is the authorized project remote. Preserve unrelated edits and pause on overlapping changes. Record the full base SHA and previous accepted SHA. Never force push, reset shared history, merge, deploy or upload secrets.
Before committing inspect staged names, diff and whitespace. Include only the intended unit. Inspect hooks for changes. Push the exact tested commit, compare the remote branch SHA with HEAD, then create an annotated checkpoint tag and verify its peeled SHA remotely. If the branch advanced unexpectedly, stop and reconcile with the owner. On partial push inspect both refs and retry only the missing operation with the identical commit. Never move an existing tag. If a tag already points to the verified unit, validate evidence and resume without duplicating work.
For rollback proposals identify the last good SHA and affected commits. Inspect the previous snapshot in a detached worktree. For a later authorized rollback use a separate recovery branch and git revert in reverse order, rerun tests and push for review. Reverting code does not restore external data. No destructive migrations.
