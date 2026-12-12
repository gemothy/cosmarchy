"""Test the source distribution, including imports that hardware-only tests skip."""
import hashlib
import json
from pathlib import Path
import re
import runpy
import shlex
import subprocess
import unittest

root=Path(__file__).resolve().parents[3]
manifest=runpy.run_path(str(root/'tools/manifest.py'))['entries']


class Distribution(unittest.TestCase):
    def test_manifest(self):
        for group in ('system','desktop'):
            mapping=list(manifest(group))
            targets={target for _,target in mapping}
            self.assertGreaterEqual(len(targets),14 if group=='desktop' else 26)
            self.assertEqual(len(targets),len(mapping))
            for path,target in mapping:
                self.assertEqual(target.is_absolute(),group=='system')
                self.assertFalse(path.is_symlink())
                self.assertNotIn('..',target.parts)
                if 'bin' in target.parts or 'sbin' in target.parts or 'system-sleep' in target.parts:
                    self.assertTrue(path.stat().st_mode & 0o111,path.name)

    def test_reference_checksums(self):
        files={str(t):p for p,t in manifest('system')}
        for directory in ['md1','esim']:
            for source in (root/'firmware'/directory).iterdir():
                if source.is_file():
                    files['$md1/'+source.name]=source
        files['/usr/local/bin/cosmarchy-radio']=root/'firmware/md1/cosmarchy-radio'
        files['/usr/local/bin/cosmarchy-esim-install']=root/'firmware/esim/cosmarchy-esim-install'
        files['/usr/local/lib/cosmarchy/activation.py']=root/'firmware/esim/activation.py'
        count=0
        for line in (root/'services/device/check-reference.sh').read_text().splitlines():
            if ' matches ' not in line or not line.startswith('check '):
                continue
            target,digest=shlex.split(line)[-2:]
            if target in files:
                self.assertEqual(hashlib.sha256(files[target].read_bytes()).hexdigest(),digest,target)
                count+=1
        self.assertGreaterEqual(count,18)

    def test_sources(self):
        for folder in ['services','config','tools','firmware']:
            for path in (root/folder).rglob('*'):
                if not path.is_file() or '__pycache__' in path.parts or 'target' in path.parts:
                    continue
                with path.open('rb') as f:
                    first=f.readline(128)
                if path.suffix=='.py' or (first.startswith(b'#!') and b'python' in first):
                    compile(path.read_bytes(),str(path),'exec')
                elif path.suffix=='.sh' or re.match(rb'#!/(?:usr/)?bin/(?:env )?(ba)?sh\b',first):
                    subprocess.run(['sh' if first.startswith(b'#!/bin/sh') else 'bash','-n',path],check=True)
                elif path.name=='manifest.json':
                    data=json.loads(path.read_text())
                    self.assertEqual(path.parent.name,data['id'])
                    for entry in data['entryPoints'].values():
                        self.assertTrue((path.parent/entry).is_file(),entry)

    def test_readme_links(self):
        for path in [root/'README.md',root/'CONTRIBUTING.md',*root.glob('firmware/*/README.md')]:
            for dest in re.findall(r'\]\(([^)\s]+)\)',path.read_text()):
                if '://' in dest or dest.startswith('#'):
                    continue
                self.assertTrue((path.parent/dest.split('#')[0]).exists(),dest)


class Observation(unittest.TestCase):
    def setUp(self):
        self.report=runpy.run_path(str(root/'tools/soak-report.py'))['summarize']
        self.rows=[dict(sample=i,seconds=i*120,free_mb=3499+i,awake=True,link=True,calls=True,
                        service=True,modem_idle=True,speech_closed=True,phone_audio_closed=True,
                        restarts=0,suspended=1,failed_suspends=0) for i in range(61)]

    def test_complete(self):
        self.assertEqual(self.report(self.rows)['duration_s'],7200)

    def test_missing_or_duplicate(self):
        for rows in (self.rows[:-1],self.rows[:60]+self.rows[59:60]):
            with self.assertRaises(ValueError):
                self.report(rows)

    def test_disturbance(self):
        for field,value in [('link',None),('restarts',1),('calls',False),('seconds',120),
                            ('phone_audio_closed',False),('error','OSError'),('failed_suspends',1)]:
            with self.subTest(field=field),self.assertRaises(ValueError):
                self.report(self.rows[:30]+[dict(self.rows[30],**{field:value})]+self.rows[31:])
