# Normalized inventories v1

UTF-8 JSON objects, no extra keys, no duplicate object keys. Each document is at most 2,000,000 bytes and each array at most 10,000 rows.

Lock schema:
```json
{
  "schema":"normalized-lock-v1",
  "context":{"project":"demo","profile":"runtime","platform":"linux-x86_64"},
  "entries":[{"ecosystem":"example","name":"alpha","instance":"root/alpha","version":"1.2.0"}],
  "declarations":[{"ecosystem":"example","name":"alpha","instance":"root/alpha","request":"^1.2"}]
}
```

Installed schema: same context and entries shape with schema `normalized-installed-v1`, no declarations. Identity is the exact triple (ecosystem, name, instance). Names, versions and identity components are case-sensitive opaque nonwhitespace tokens, 1–200 characters. Requests are opaque nonempty strings ≤200 characters without control characters. Caller chooses consistent instance names (e.g. distinct nested package paths, or package+slot names). Same package name can have multiple installed versions at different instances. Do not use arbitrary row numbers for otherwise unstable instance identities.

Lock entries are the exact expected resolved installation for the declared profile. Exclude optional/dev/platform dependencies only as justified by a trusted export and user-selected scope; the helper does not perform selection. Declare direct requests separately, linked to expected resolved instance identities. A missing declaration resolution counts as mismatch. Resolved entries with no direct declaration are counted neutrally, not claimed transitive. The request text is not evaluated. Compare versions literally, so `1.0` differs from `1.0.0`.

Mismatch arrays contain row positions, not package names or values. Pairs are [lock row, installed row]. Duplicate pairs identify first occurrence and subsequent duplicate within each document. Context mismatch or duplicate identity prevents comparison; all-empty is review, not evidence of successful installation.

Only caller-selected regular non-symlink inputs are supported; parent path symlinks and concurrent file changes are not adversarially sandboxed. This is a local consistency check, not provenance or security validation.
