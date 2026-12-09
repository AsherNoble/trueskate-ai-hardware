#!/bin/sh
# ERC + strict DRC with schematic parity; prints a summary. Usage: check.sh <tag>
cd "$(dirname "$0")/.." || exit 1
CLI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
$CLI sch erc --format json --severity-all -o review/erc.json design/tsai-foc6-v2.kicad_sch >/dev/null 2>&1
$CLI pcb drc --format json --severity-all --schematic-parity -o "review/drc-$1.json" design/tsai-foc6-v2.kicad_pcb >/dev/null 2>&1
python3 -I - "$1" <<'PY'
import json,sys,collections
e=json.load(open('review/erc.json'));v=[x for s in e['sheets'] for x in s['violations']]
print('ERC',len(v),collections.Counter(x['type'] for x in v).most_common())
d=json.load(open(f'review/drc-{sys.argv[1]}.json'))
print('DRC',len(d['violations']),collections.Counter(x['type'] for x in d['violations']).most_common())
print('unconnected',len(d['unconnected_items']),'parity',len(d['schematic_parity']))
for x in d['violations']: print(' ',x['type'],'|',' / '.join(i['description'][:55] for i in x['items']))
PY
