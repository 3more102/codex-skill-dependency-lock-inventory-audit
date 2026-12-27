import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
CLI=ROOT/'.agents/skills/dependency-lock-inventory-audit/scripts/audit.py'
LOCK=json.loads((ROOT/'examples/lock.json').read_text())
MATCH=json.loads((ROOT/'examples/installed-match.json').read_text())
FAIL=json.loads((ROOT/'examples/installed-mismatch.json').read_text())

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)
        self.lock=copy.deepcopy(LOCK)
        self.inst=copy.deepcopy(MATCH)
    def run_case(self, code=0, lock_raw=None, inst_raw=None):
        a,b=self.path/'lock.json',self.path/'installed.json'
        a.write_bytes(lock_raw if lock_raw is not None else json.dumps(self.lock).encode())
        b.write_bytes(inst_raw if inst_raw is not None else json.dumps(self.inst).encode())
        before=[hashlib.sha256(p.read_bytes()).hexdigest() for p in (a,b)]
        p=subprocess.run([sys.executable,str(CLI),str(a),str(b)],capture_output=True,text=True,timeout=5)
        self.assertEqual(p.returncode,code,p.stdout+p.stderr)
        self.assertEqual(p.stderr,'')
        self.assertEqual(before,[hashlib.sha256(f.read_bytes()).hexdigest() for f in (a,b)])
        return json.loads(p.stdout)
    def test_match_reordered_instances(self):
        r=self.run_case()
        self.assertEqual((r['status'],r['exact_version_matches'],r['declared_resolved_count'],r['resolved_without_declaration_count']),('MATCH',3,1,2))
    def test_synthetic_failure_exact_positions(self):
        self.inst=copy.deepcopy(FAIL)
        r=self.run_case(1)
        self.assertEqual((r['missing_lock_rows'],r['unexpected_installed_rows'],r['version_mismatch_pairs']),([2],[3],[[1,1]]))
    def test_missing(self):
        self.inst['entries'].pop(0)
        self.assertEqual(self.run_case(1)['missing_lock_rows'],[3])
    def test_unexpected(self):
        self.inst['entries'].append(dict(self.inst['entries'][0],instance='other'))
        self.assertEqual(self.run_case(1)['unexpected_installed_rows'],[4])
    def test_version_is_literal(self):
        self.inst['entries'][0]['version']='3.0.0'
        self.assertEqual(self.run_case(1)['version_mismatch_pairs'],[[3,1]])
    def test_case_sensitive_names(self):
        self.inst['entries'][0]['name']='Common'
        r=self.run_case(1); self.assertEqual((r['missing_lock_rows'],r['unexpected_installed_rows']),([3],[1]))
    def test_ecosystem_disambiguates_identity(self):
        extra=dict(self.lock['entries'][0],ecosystem='other')
        self.lock['entries'].append(extra); self.inst['entries'].append(extra)
        self.assertEqual(self.run_case()['exact_version_matches'],4)
    def test_nested_instance_distinguishes_versions(self):
        self.inst['entries'][0]['instance']='root/alpha/common'
        self.assertEqual(self.run_case(2)['duplicate_installed_entries'],[[1,3]])
    def test_lock_duplicate_same_version(self):
        self.lock['entries'].append(self.lock['entries'][0])
        r=self.run_case(2); self.assertEqual(r['duplicate_lock_entries'],[[1,4]]); self.assertNotIn('exact_version_matches',r)
    def test_lock_duplicate_conflicting_version(self):
        self.lock['entries'].append(dict(self.lock['entries'][0],version='9.9'))
        self.assertEqual(self.run_case(2)['duplicate_lock_entries'],[[1,4]])
    def test_installed_duplicate_same_version(self):
        self.inst['entries'].append(self.inst['entries'][0])
        self.assertEqual(self.run_case(2)['duplicate_installed_entries'],[[1,4]])
    def test_declaration_duplicate(self):
        self.lock['declarations'] *= 2
        self.assertEqual(self.run_case(2)['duplicate_declarations'],[[1,2]])
    def test_unresolved_declaration(self):
        self.lock['declarations'][0]['instance']='absent'
        self.assertEqual(self.run_case(1)['unresolved_declaration_rows'],[1])
    def test_request_not_range_evaluation(self):
        self.lock['declarations'][0]['request']='>= 999'
        self.assertEqual(self.run_case()['status'],'MATCH')
    def test_no_declarations_is_neutral(self):
        self.lock['declarations']=[]
        self.assertEqual(self.run_case()['resolved_without_declaration_count'],3)
    def test_empty_both_review(self):
        self.lock['entries']=[]; self.lock['declarations']=[]; self.inst['entries']=[]
        self.assertEqual(self.run_case(3)['status'],'REVIEW')
    def test_empty_expected_nonempty_actual_fail(self):
        self.lock['entries']=[]; self.lock['declarations']=[]
        self.assertEqual(self.run_case(1)['unexpected_installed_rows'],[1,2,3])
    def test_nonempty_expected_empty_actual_fail(self):
        self.inst['entries']=[]
        self.assertEqual(self.run_case(1)['missing_lock_rows'],[1,2,3])
    def test_empty_unresolved_declaration_fails(self):
        self.lock['entries']=[]; self.inst['entries']=[]
        self.assertEqual(self.run_case(1)['unresolved_declaration_rows'],[1])
    def test_profile_context_mismatch(self):
        self.inst['context']['profile']='dev'
        r=self.run_case(2); self.assertFalse(r['context_match']); self.assertNotIn('missing_lock_rows',r)
    def test_project_context_mismatch(self):
        self.inst['context']['project']='elsewhere'
        self.assertFalse(self.run_case(2)['context_match'])
    def test_platform_context_mismatch(self):
        self.inst['context']['platform']='other'
        self.assertFalse(self.run_case(2)['context_match'])
    def test_extra_field_rejected(self):
        self.lock['entries'][0]['optional']=True
        self.assertEqual(self.run_case(2)['status'],'INVALID')
    def test_missing_field_rejected(self):
        del self.inst['entries'][0]['version']
        self.assertEqual(self.run_case(2)['status'],'INVALID')
    def test_unknown_schema_rejected(self):
        self.inst['schema']='unknown'
        self.assertEqual(self.run_case(2)['status'],'INVALID')
    def test_non_string_version(self):
        self.inst['entries'][0]['version']=3
        self.assertEqual(self.run_case(2)['status'],'INVALID')
    def test_blank_identity(self):
        self.inst['entries'][0]['instance']=''
        self.assertEqual(self.run_case(2)['status'],'INVALID')
    def test_whitespace_token(self):
        self.inst['entries'][0]['name']='a b'
        self.assertEqual(self.run_case(2)['status'],'INVALID')
    def test_unicode_whitespace_token(self):
        self.inst["entries"][0]["name"]="a\u00a0b"
        self.assertEqual(self.run_case(2)["status"],"INVALID")
    def test_unicode_control_token(self):
        self.inst["entries"][0]["name"]="a\u0085b"
        self.assertEqual(self.run_case(2)["status"],"INVALID")
    def test_control_request(self):
        self.lock['declarations'][0]['request']='^1\n2'
        self.assertEqual(self.run_case(2)['status'],'INVALID')
    def test_blank_request(self):
        self.lock['declarations'][0]['request']=' '
        self.assertEqual(self.run_case(2)['status'],'INVALID')
    def test_bad_unicode(self):
        self.inst['entries'][0]['name']='\ud800'
        self.assertEqual(self.run_case(2)['status'],'INVALID')
    def test_duplicate_json_key(self):
        self.assertEqual(self.run_case(2,lock_raw=b'{"schema":"x","schema":"y"}')['status'],'INVALID')
    def test_bad_json(self):
        self.assertEqual(self.run_case(2,inst_raw=b'{"x":')['status'],'INVALID')
    def test_nonfinite_json(self):
        self.assertEqual(self.run_case(2,inst_raw=b'{"x":NaN}')['status'],'INVALID')
    def test_non_utf8(self):
        self.assertEqual(self.run_case(2,inst_raw=b'\xff')['status'],'INVALID')
    def test_size_bound(self):
        self.assertEqual(self.run_case(2,inst_raw=b' '*2_000_001)['status'],'INVALID')
    def test_row_bound(self):
        self.inst['entries']=[self.inst['entries'][0]]*10_001
        self.assertEqual(self.run_case(2)['status'],'INVALID')
    def test_missing_path(self):
        p=subprocess.run([sys.executable,str(CLI),str(self.path/'missing'),str(self.path/'other')],capture_output=True,text=True,timeout=5)
        self.assertEqual(p.returncode,2)
        self.assertNotIn(str(self.path),p.stdout+p.stderr)
    def test_symlink_rejected(self):
        real=self.path/'real.json'; real.write_text(json.dumps(self.lock))
        link=self.path/'link.json'; link.symlink_to(real)
        p=subprocess.run([sys.executable,str(CLI),str(link),str(real)],capture_output=True,text=True,timeout=5)
        self.assertEqual(p.returncode,2)
    def test_output_no_package_labels_or_values(self):
        self.inst=copy.deepcopy(FAIL)
        text=json.dumps(self.run_case(1))
        for private in ('root/alpha','synthetic-demo','surplus','1.3.0'):
            self.assertNotIn(private,text)
    def test_deterministic_repeat(self):
        self.inst=copy.deepcopy(FAIL)
        self.assertEqual(self.run_case(1),self.run_case(1))
    def test_unicode_identity_exact_not_normalized(self):
        self.lock['entries'][2]['name']='é'
        self.inst['entries'][0]['name']='e\u0301'
        r=self.run_case(1); self.assertEqual((r['missing_lock_rows'],r['unexpected_installed_rows']),([3],[1]))

if __name__=='__main__':
    unittest.main()
