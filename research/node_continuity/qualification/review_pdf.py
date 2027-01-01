"""Mechanical readback only. Requires PyMuPDF, pypdf and Poppler."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from pypdf import PdfReader
import fitz

def check(ok, label):
    if not ok: raise ValueError(label)

def read(pdf):
    with fitz.open(pdf) as doc:
        lang=pdf.stem.removeprefix("Node-")
        pages=len(doc)
        expected=2 if lang=="Founder" else 14
        check(pages==expected,"unexpected pages")
        for page in doc:
            check(page.rect.width==612 and page.rect.height==828,"page size")
            for x0,y0,x1,y1,word,*_ in page.get_text("words"):
                check(page.rect.contains(fitz.Rect(x0,y0,x1,y1)),"text beyond page")
                check("\ufffd" not in word,"unmapped glyph")
        details={"pdf_sha256":sha256(pdf.read_bytes()).hexdigest(),"pages":pages}
        if lang!='Founder':
            parsed=PdfReader(pdf)
            toc=[parsed.get_page_number(a.get_object()['/Dest'][0].get_object())+1
                 for a in parsed.pages[1]['/Annots']]
            check(toc==list(range(3,15)),"TOC")
            sources=[l.get("uri","") for l in doc[-1].get_links()]
            check(len(set(sources))==13 and all(x.startswith("https://") for x in sources),"source links")
            check(sources[0].endswith("index.html" if lang=="EN" else "fr.html"),"language")
            mandatory=["49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8",
               "c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d",
               "352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0",
               "fc7e5ecedb24e8252e6f1070ba6ebd0ac124a1d9edbd43cdaf682513e34dc9c4",
               "ed882792f45e728f96b01c9829a1f6bba0d8b80f7751e41899fe1dfa356e02c4",
               "e182f87cda44834c68e74d972fd1a9135703f575"]
            text=''.join(''.join(page.get_text().split()) for page in doc)
            check(all(x in text for x in mandatory),"digest or receipt")
            details.update(internal_destinations=len(toc),source_annotations=len(sources),pins_checked=len(mandatory))
        with TemporaryDirectory() as temp:
            prefix=Path(temp)/"proof"
            subprocess.run(["pdftoppm","-r","144","-png",pdf,prefix], check=True)
            check(len(list(Path(temp).glob("proof-*.png")))==expected,"raster count")
            details.update(raster_dpi=144)
        return details

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("directory",type=Path)
    args=parser.parse_args()
    print(json.dumps({"scope":"Mechanical PDF readback. Source URLs checked as annotations only.",
          "test_sha256":sha256(Path(__file__).read_bytes()).hexdigest(),
          "publications":{n:read(args.directory/n) for n in ("Node-EN.pdf","Node-FR.pdf","Node-Founder.pdf")}},indent=2,sort_keys=True))
