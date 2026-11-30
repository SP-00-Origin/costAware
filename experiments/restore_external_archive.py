"""Reassemble a checksum-verified external evidence archive from Git-sized parts."""
import argparse
import hashlib
import json
from pathlib import Path


def restore(folder,output):
    folder,output=Path(folder),Path(output)
    info=json.loads((folder/'archive_parts.json').read_text())
    if output.exists():
        raise FileExistsError('Choose a new output path;existing archives are preserved')
    combined=hashlib.sha256()
    with output.open('xb') as target:
        for part in info['parts']:
            if Path(part['name']).name!=part['name']:
                raise ValueError('Archive part must be a simple filename')
            data=(folder/part['name']).read_bytes()
            assert len(data)==part['bytes']
            assert hashlib.sha256(data).hexdigest()==part['sha256']
            target.write(data)
            combined.update(data)
    assert combined.hexdigest()==info['original_sha256'],'Combined archive hash mismatch'
    print('Verified reconstructed archive:',output)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    restore(args.folder,args.output)
