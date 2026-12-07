import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def clean_makstat(raw):
    # The final dataset removed the track field without reformatting the file.
    return re.sub(rb'(?m)^[ \t]*"track": "constructed",\r?\n', b'', raw)


def rebuild_archive(path, reference, remove_track):
    buffer = io.BytesIO()
    with ZipFile(path) as original, ZipFile(buffer, 'w') as rebuilt:
        if original.namelist() != list(reference['members']):
            raise SystemExit(f'Archive member list differs in {path.name}')
        for name, expected_hash in reference['members'].items():
            data = original.read(name)
            if remove_track and name.endswith('/data/pilot-v1.json'):
                data = clean_makstat(data)
            if sha256(data) != expected_hash:
                raise SystemExit(f'JSON bytes differ in {path.parent.name}/{name}')
            info = ZipInfo(name, tuple(reference['zip_timestamp']))
            info.create_system = 0  # The original archives were produced on Windows.
            rebuilt.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=7)
    path.write_bytes(buffer.getvalue())


parser = argparse.ArgumentParser(description='Rebuild and verify the frozen benchmark datasets.')
parser.add_argument('--output', type=Path, help='Export the verified data to this new folder.')
args = parser.parse_args()
if args.output is not None and args.output.exists():
    parser.error('--output must name a new folder')

folder = Path(__file__).resolve().parent
expected = json.loads((folder / 'expected.json').read_text(encoding='utf-8'))
input_archive = folder / 'inputs.zip'
input_hash = (folder / 'inputs.sha256').read_text(encoding='utf-8').strip()
if sha256(input_archive.read_bytes()) != input_hash:
    raise SystemExit('The frozen input archive has changed.')

with TemporaryDirectory(prefix='claim-datasets-') as temporary:
    workspace = Path(temporary)
    inputs = workspace / 'inputs'
    with ZipFile(input_archive) as archive:
        archive.extractall(inputs)
    (workspace / 'data').mkdir()

    steps = [
        ('makstat.py', [inputs / 'makstat']),
        ('makstat_wording.py', []),
        ('eurostat.py', [inputs / 'eurostat']),
        ('published.py', []),
    ]
    for name, input_args in steps:
        print(f'Running {name}', flush=True)
        result = subprocess.run([sys.executable, folder / 'steps' / name, *input_args, 'write'],
                                cwd=workspace, stdout=subprocess.PIPE)
        if result.returncode:
            sys.stdout.buffer.write(result.stdout)
            result.check_returncode()

    shutil.copyfile(inputs / 'pilot' / 'pilot-v1.json', workspace / 'data' / 'pilot-v1.json')
    for filename in ('makstat-v1.json', 'starter.json'):
        path = workspace / 'data' / 'makstat' / filename
        path.write_bytes(clean_makstat(path.read_bytes()))

    member_count = 0
    for relative, reference in expected.items():
        path = workspace / relative
        if 'members' in reference:
            rebuild_archive(path, reference, remove_track=path.parent.name == 'makstat')
            member_count += len(reference['members'])
        if sha256(path.read_bytes()) != reference['sha256']:
            raise SystemExit(f'File bytes differ in {relative}')
        print(f'Exact match {relative}')

    print(f'Verified {len(expected)} files and {member_count} JSON archive members.')
    if args.output is not None:
        args.output.mkdir(parents=True)
        shutil.copytree(workspace / 'data', args.output / 'data')
        print(f'Exported {args.output / "data"}')
