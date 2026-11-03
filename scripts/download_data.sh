#!/usr/bin/env bash
# Download the NHANES 2021-2023 (cycle L) public files used in this project into data/raw/.
set -euo pipefail
mkdir -p "$(dirname "$0")/../data/raw"
cd "$(dirname "$0")/../data/raw"
BASE="https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2021/DataFiles"
for f in DEMO_L BMX_L BPXO_L BPQ_L; do
  curl -fsSL -o "$f.xpt" "$BASE/$f.xpt"
  echo "downloaded $f.xpt"
done
