"""Extract the protocol's public UCI meter columns from its checksummed original archive."""
from argparse import ArgumentParser
import gzip
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def extract(archive, output):
    study = json.loads((HERE / 'study.json').read_bytes())
    if sha256(archive.read_bytes()).hexdigest() != study['original_archive_sha256']:
        raise ValueError('original UCI archive checksum differs')
    results = {study[key].encode('ascii'): [] for key in ('training_date', 'held_out_date')}
    with ZipFile(archive) as source, source.open('household_power_consumption.txt') as lines:
        header = next(lines).strip().split(b';')
        picks = [header.index(column.encode('ascii')) for column in study['source_columns']]
        for line in lines:
            date = line.partition(b';')[0]
            if date in results:
                fields = line.rstrip(b'\r\n').split(b';')
                results[date].append(b';'.join(fields[i] for i in picks))
    output.mkdir(parents=True, exist_ok=True)
    pins = {}
    for day, records in results.items():
        date = day.decode('ascii'); content = b'\n'.join([b';'.join(header[i] for i in picks), *records])+b'\n'
        (output / (date.replace('/','-')+'.csv.gz')).write_bytes(gzip.compress(content,mtime=0))
        pins[date] = sha256(content).hexdigest()
    (output/'source-pins.json').write_text(json.dumps(pins,sort_keys=True,indent=2)+'\n')


if __name__ == '__main__':
    parser=ArgumentParser(description=__doc__); parser.add_argument('archive',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args();extract(args.archive,args.output)
