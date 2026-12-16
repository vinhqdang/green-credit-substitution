"""Build the Climate Policy upload files in submission_climate_policy/: figures as
300-dpi LZW-compressed TIFFs numbered in manuscript order, a zip of the LaTeX sources,
and copies of the manuscript, supplement and cover-letter PDFs."""
import re
import shutil
import zipfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).parent
FIGDIR = HERE.parent / 'output' / 'figures'
OUT = HERE / 'submission_climate_policy'

SOURCES = ['manuscript.tex', 'manuscript_with_authors.tex', 'chicago_refs.tex', 'references.bib',
           'supplementary_material.tex']


def figure_order(name='manuscript.tex'):
    tex = (HERE / name).read_text()
    return re.findall(r'\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}', tex)


def main():
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob('Figure*.tif'):
        old.unlink()
    names = figure_order()
    supp_names = figure_order('supplementary_material.tex')
    for n, name in enumerate(names, start=1):
        im = Image.open(FIGDIR / name).convert('RGB')
        im.save(OUT / f'Figure{n}.tif', dpi=(300, 300), compression='tiff_lzw')
        print(f'Figure{n}.tif  <- {name}  {im.size}')
    with zipfile.ZipFile(OUT / 'LaTeX_source_files.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for src in SOURCES:
            z.write(HERE / src, src)
        for name in dict.fromkeys(names + supp_names):
            z.write(FIGDIR / name, f'figures/{name}')
    for pdf in ['manuscript.pdf', 'manuscript_with_authors.pdf', 'supplementary_material.pdf',
                'cover_letter_climate_policy.pdf']:
        shutil.copy(HERE / pdf, OUT / pdf)
    print(f'wrote {OUT}')


if __name__ == '__main__':
    main()
