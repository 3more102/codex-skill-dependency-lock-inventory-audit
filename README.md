# Dependency Lock Inventory Audit — Codex skill

An offline dependency evidence checker for comparing a deliberately normalized lock inventory to an independently exported installed snapshot. It handles multiple package instances, missing/unexpected instances, exact version mismatch and unresolved direct declaration references without treating every undeclared resolved package as an error.

## Install

Clone/download this repository. Copy the complete `.agents/skills/dependency-lock-inventory-audit` directory into the corresponding `.agents/skills/` in your target Codex project. Select the skill using `$dependency-lock-inventory-audit` and provide the two normalized JSON files. Python 3.9+ is required for the helper; no third-party dependencies.

Direct repeatable examples:
```sh
python3 .agents/skills/dependency-lock-inventory-audit/scripts/audit.py examples/lock.json examples/installed-match.json
python3 .agents/skills/dependency-lock-inventory-audit/scripts/audit.py examples/lock.json examples/installed-mismatch.json
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

The first returns MATCH (0); second MISMATCH (1). Invalid or incomparable evidence exits 2; two empty inventories require REVIEW (3). Schema and scope: [schema.md](.agents/skills/dependency-lock-inventory-audit/references/schema.md).

All examples are invented package records, not real-world dependency snapshots. The helper does not parse any native lockfile, run package managers, evaluate version ranges, verify hashes, detect vulnerabilities or prove a real installation. No Codex live-agent invocation is tested here; the local executable and skill validator are tested.
