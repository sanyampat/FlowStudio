"""Collect local evidence for human redistribution review, not legal clearance."""
import argparse
import hashlib
from importlib import metadata
import json
from pathlib import Path
import platform
import shutil
import sys


def digest(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()


def inventory_files(root):
    rows=[]
    for p in sorted(root.rglob('*')):
        if p.is_file():
            if p.name.lower() in {'interception.dll','interception.sys','install-interception.exe','keyboard.sys','mouse.sys','interception.zip'}:
                raise ValueError('Forbidden external driver asset in distribution: '+p.relative_to(root).as_posix())
            h=digest(p)
            if h in {'ab88164c11b1b48488772d4c3bfaa4509d5b0ae9dbc5a691dc4f96f0260443c8', 'ad038963d6413055765128b0b931f6e765147c9916dba79e65d872b261f9af10', 'e137863a79da797f08e7a137280ff2a123809044a888fd75ce9c973198915abe'}:
                raise ValueError('External driver asset found under unexpected name.')
            rows.append({'path':p.relative_to(root).as_posix(),'bytes':p.stat().st_size,'sha256':h})
    return rows


def collect(dist, out):
    out.mkdir(parents=True,exist_ok=True)
    notices=out/'notices'; notices.mkdir(exist_ok=True)
    packages=[]
    for pkg in sorted(metadata.distributions(),key=lambda d:(d.metadata.get('Name') or '').lower()):
        name=pkg.metadata.get('Name') or 'unknown'
        row={'name':name,'version':pkg.version,'license_expression':pkg.metadata.get('License-Expression'),'license':pkg.metadata.get('License'), 'classifiers':[x for x in pkg.metadata.get_all('Classifier',[]) if x.startswith('License ::')], 'project_urls':pkg.metadata.get_all('Project-URL',[]),'notice_files':[]}
        safe=''.join(c for c in name if c.isalnum() or c in '-_.')
        for entry in pkg.files or []:
            parts=entry.parts
            # Only metadata license/notice files, not arbitrary package resources.
            if not parts or not parts[0].endswith('.dist-info') or '..' in parts: continue
            if not (any('license' in part.lower() or 'notice' in part.lower() or part.lower().startswith('copying') for part in parts[1:])): continue
            src=Path(pkg.locate_file(entry))
            if src.is_file():
                target=notices/safe/Path(*parts[1:]); target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(src,target); row['notice_files'].append(target.relative_to(out).as_posix())
        packages.append(row)
    python_notices=[]
    for candidate in (Path(sys.base_prefix)/'LICENSE.txt',Path(sys.base_prefix)/'LICENSE'):
        if candidate.is_file():
            dst=notices/'Python'/candidate.name; dst.parent.mkdir(exist_ok=True); shutil.copyfile(candidate,dst); python_notices.append(dst.relative_to(out).as_posix())
    report={'schema':1,'review_status':'UNREVIEWED — not redistribution clearance','python':platform.python_version(),'architecture':platform.machine(),'python_notices':python_notices,'build_environment_packages':packages,'application_payload':inventory_files(dist)}
    (out/'dependency-inventory.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    (out/'READ_ME_FIRST.txt').write_text('Inventory and wheel notices are evidence only. Review exact shipped libraries, plugins, native runtimes and build tools. Supply corresponding source and replacement/rebuild materials as applicable. See THIRD_PARTY.md and docs/LICENSING.md. Do not publish an unreviewed installer.\n',encoding='utf-8')
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('dist',type=Path); p.add_argument('out',type=Path); args=p.parse_args()
    r=collect(args.dist,args.out); print(f"Recorded {len(r['build_environment_packages'])} build packages and {len(r['application_payload'])} application files. Manual licensing review required.")
