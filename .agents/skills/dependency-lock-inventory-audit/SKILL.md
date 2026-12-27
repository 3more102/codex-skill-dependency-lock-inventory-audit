---
name: dependency-lock-inventory-audit
description: Compare caller-selected normalized dependency lock and installed inventories for the same declared project, environment profile and platform, detecting missing or unexpected resolved package instances, exact version discrepancies and unresolved direct declarations. Use when auditing reproducible dependency snapshots; not for parsing native lockfiles, validating version ranges or checking vulnerabilities.
---

# Dependency lock inventory audit

Use the helper when two comparable inventories have been deliberately exported and normalized by the caller or a trusted existing tool. Read [the schema](references/schema.md) before constructing inventories. Do not infer what belongs in a profile, silently normalize package names or assume optional/development entries should be installed. Keep nested versions distinct using caller-defined instance identities.

Run `python3 .agents/skills/dependency-lock-inventory-audit/scripts/audit.py lock.json installed.json` from the installed project (or resolve the script relative to this skill). The tool reads only selected files, never installs dependencies or connects to the network.

Interpret status and exit code together: MATCH/0 means exact agreement within the declared populated inventory; MISMATCH/1 gives row positions; INVALID/2 means inputs cannot be compared; REVIEW/3 means both are empty. Investigate mismatches at their cited 1-based row positions. A declaration request is opaque text; a resolved package without a direct declaration may be transitive, so it is not automatically an error. If a lock or snapshot cannot be normalized reliably, report that limitation instead of claiming a successful audit.

Do not claim actual package-manager lock compatibility, version-range satisfaction, dependency graph validity, complete installation, security, origin, artifact identity or runtime reproducibility from the result.
