#!/usr/bin/env python3
"""Compare explicit, normalized lock and installed inventories. Offline."""
import argparse
import json
import os
import pathlib
import re
import stat
import sys
import unicodedata

MAX_BYTES = 2_000_000
MAX_ROWS = 10_000
TOKEN = re.compile(r"[^\x00-\x20\x7f]{1,200}")

class Invalid(ValueError):
    pass

def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise Invalid("duplicate JSON object key")
        obj[key] = value
    return obj

def reject_constant(_):
    raise Invalid("nonfinite JSON constant")

def read(path):
    p = pathlib.Path(path)
    if not p.is_file() or p.is_symlink():
        raise Invalid("input must be a regular non-symlink file")
    with p.open("rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise Invalid("input must be regular")
        b = f.read(MAX_BYTES + 1)
    if len(b) > MAX_BYTES:
        raise Invalid("input exceeds size bound")
    return json.loads(b.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant)

def exact_fields(value, required, where):
    if not isinstance(value, dict) or set(value) != set(required):
        raise Invalid(f"{where}: unexpected or missing fields")

def token(value, where):
    if not isinstance(value, str) or not TOKEN.fullmatch(value):
        raise Invalid(f"{where}: expected nonempty token without whitespace/control")
    # JSON permits escaped lone surrogate code units; they're not Unicode scalars.
    if any(c.isspace() or unicodedata.category(c) in ("Cc", "Cs") for c in value):
        raise Invalid(f"{where}: invalid whitespace, control or Unicode scalar")
    return value

def rows(value, where):
    if not isinstance(value, list) or len(value) > MAX_ROWS:
        raise Invalid(f"{where}: expected array within row bound")
    return value

def context(value):
    exact_fields(value, ("project", "profile", "platform"), "context")
    return tuple(token(value[k], "context") for k in ("project", "profile", "platform"))

def identity(row, where):
    return tuple(token(row[k], where) for k in ("ecosystem", "name", "instance"))

def inventory(obj, lock):
    keys = ("schema", "context", "entries", "declarations") if lock else ("schema", "context", "entries")
    exact_fields(obj, keys, "inventory")
    expected = "normalized-lock-v1" if lock else "normalized-installed-v1"
    if obj["schema"] != expected:
        raise Invalid("unknown inventory schema")
    ctx = context(obj["context"])
    entries = {}
    duplicates = []
    for i, row in enumerate(rows(obj["entries"], "entries"), 1):
        exact_fields(row, ("ecosystem", "name", "instance", "version"), "entry")
        key = identity(row, "entry identity")
        ver = token(row["version"], "version")
        if key in entries:
            duplicates.append([entries[key][1], i])
        else:
            entries[key] = (ver, i)
    declared = {}
    declaration_dupes = []
    if lock:
        for i, row in enumerate(rows(obj["declarations"], "declarations"), 1):
            exact_fields(row, ("ecosystem", "name", "instance", "request"), "declaration")
            key = identity(row, "declaration identity")
            # Request is opaque text, not a semver expression to be evaluated.
            request = row["request"]
            if not isinstance(request, str) or not request.strip() or len(request) > 200 or any(unicodedata.category(c) in ("Cc", "Cs") for c in request):
                raise Invalid("invalid declaration request")
            if key in declared:
                declaration_dupes.append([declared[key], i])
            else:
                declared[key] = i
    return ctx, entries, duplicates, declared, declaration_dupes

def audit(lock, installed):
    lc, le, ld, declarations, dd = inventory(lock, True)
    ic, ie, idup, _, _ = inventory(installed, False)
    out = {"status": "INVALID", "lock_rows": len(lock["entries"]),
           "installed_rows": len(installed["entries"]), "declaration_rows": len(lock["declarations"]),
           "context_match": lc == ic,
           "duplicate_lock_entries": ld, "duplicate_installed_entries": idup,
           "duplicate_declarations": dd}
    if lc != ic or ld or idup or dd:
        out["reason"] = "incomparable context or ambiguous identity"
        return out, 2
    missing = sorted(le[k][1] for k in le.keys()-ie.keys())
    unexpected = sorted(ie[k][1] for k in ie.keys()-le.keys())
    shared = le.keys() & ie.keys()
    mismatch = sorted([le[k][1], ie[k][1]] for k in shared if le[k][0] != ie[k][0])
    unresolved = sorted(declarations[k] for k in declarations.keys()-le.keys())
    out.update(missing_lock_rows=missing, unexpected_installed_rows=unexpected,
               version_mismatch_pairs=mismatch, unresolved_declaration_rows=unresolved,
               exact_version_matches=len(shared)-len(mismatch),
               declared_resolved_count=len(declarations)-len(unresolved),
               resolved_without_declaration_count=len(le.keys()-declarations.keys()))
    if missing or unexpected or mismatch or unresolved:
        out["status"] = "MISMATCH"
        return out, 1
    if not le:
        out["status"] = "REVIEW"
        out["reason"] = "both inventories are empty; evidence scope needs review"
        return out, 3
    out["status"] = "MATCH"
    return out, 0

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lock", help="normalized expected lock inventory JSON")
    parser.add_argument("installed", help="normalized installed inventory JSON")
    args = parser.parse_args()
    try:
        out, code = audit(read(args.lock), read(args.installed))
    except (OSError, UnicodeError, ValueError, RecursionError, OverflowError):
        # Error output deliberately excludes paths, keys, package names and values.
        out, code = {"status":"INVALID", "reason":"malformed, unsupported or unreadable input"}, 2
    print(json.dumps(out, sort_keys=True, indent=2, ensure_ascii=True))
    return code

if __name__ == "__main__":
    sys.exit(main())
