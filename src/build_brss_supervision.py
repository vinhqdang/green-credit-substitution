"""Build the banking-supervision indices from the World Bank Bank Regulation and
Supervision Survey (2019 wave, 2021-04-26 public release, CC BY 4.0).

Writes data/brss_supervision.csv (one row per jurisdiction) and
data/brss_supervision_by_survey.csv (one row per economy-survey-year in both samples).
Run from the repository root."""
import subprocess
import sys
import tempfile
from pathlib import Path

WORKBOOK = Path('data/external/brss_2019_public_release_2021-04-26.xlsx')
HERE = Path(__file__).parent / 'brss'

with tempfile.TemporaryDirectory() as tmp:
    stem = str(Path(tmp) / 'indices')
    subprocess.run([sys.executable, str(HERE / 'build_indices.py'), str(WORKBOOK), stem], check=True)
    subprocess.run([sys.executable, str(HERE / 'write_outputs.py'), stem + '.json'], check=True)
