"""Render MIT-licensed Tabler SVGs as Lingua study cards.

Only explicitly mapped concepts are included. Existing original illustrations
are not changed. Symbols for abstract concepts are illustrative, not quiz clues.
"""
import base64
import csv
import hashlib
import io
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import cairosvg
from PIL import Image

PACKAGE=Path("node_modules/@tabler/icons")
VERSION="3.53.0"
BASE=Path("content/art.json")
OUTPUT=Path("content/art-extra.json")
MAPPING=Path("scripts/art_map.txt")
NS="http://www.w3.org/2000/svg"

def build():
    original=json.loads(BASE.read_text(encoding="utf-8"))
    source_license=next((p for p in (PACKAGE/"LICENSE",PACKAGE/"LICENSE.md",PACKAGE/"LICENSE.txt") if p.is_file()),None)
    if source_license is None:
        raise FileNotFoundError("Tabler MIT license not found")
    license_text=source_license.read_text(encoding="utf-8")
    assert "Permission is hereby granted" in license_text
    assert "Copyright" in license_text
    palette=["#9675ce","#657fb6","#5e9d98","#b97660","#bd9250"]
    used_icons=set()
    entries=[]
    missing=[]
    rejected=[]
    for row in csv.DictReader(MAPPING.open(encoding="utf-8"),delimiter="|"):
        icon=row["icon"]
        if not re.fullmatch(r"[a-z0-9-]+",icon):
            raise ValueError(icon)
        if icon in used_icons:
            rejected.append({"icon":icon,"reason":"duplicate visual"});continue
        source=PACKAGE/"icons"/"outline"/(icon+".svg")
        if not source.is_file():
            missing.append(icon);continue
        root=ET.parse(source).getroot()
        if root.get("viewBox")!="0 0 24 24":
            rejected.append({"icon":icon,"reason":"unexpected viewBox"});continue
        if any(el.tag.split("}")[-1] not in {"svg","g","path","circle","rect","line","polyline","polygon","ellipse"} for el in root.iter()):
            rejected.append({"icon":icon,"reason":"unsupported element"});continue
        if any(any(k.lower().startswith("on") or k.split("}")[-1]=="href" for k in el.attrib) for el in root.iter()):
            raise ValueError("external or event attribute")
        ET.register_namespace("",NS)
        color=palette[int(hashlib.sha256(icon.encode()).hexdigest()[:8],16)%len(palette)]
        root.set("x","28");root.set("y","24");root.set("width","136");root.set("height","136")
        root.set("stroke",color);root.set("stroke-width","1.65")
        root.set("fill","none")
        for element in root.iter():
            for attr in ("fill","stroke"):
                if element.get(attr)=="currentColor":element.set(attr,color)
        svg=ET.tostring(root,encoding="unicode")
        card=f'<svg xmlns="{NS}" width="192" height="192" viewBox="0 0 192 192"><rect width="192" height="192" rx="24" fill="#f8f5ff"/><circle cx="96" cy="94" r="86" fill="#e1d7f6"/><ellipse cx="96" cy="167" rx="57" ry="6" fill="#c4a4ef"/>{svg}</svg>'
        rendered=cairosvg.svg2png(bytestring=card.encode(),output_width=192,output_height=192)
        img=Image.open(io.BytesIO(rendered)).convert("RGB")
        assert img.size==(192,192)
        assert len(img.getcolors(192*192))>8
        buffer=io.BytesIO()
        img.save(buffer,"PNG",optimize=True)
        image=buffer.getvalue()
        used_icons.add(icon)
        entries.append({"symbol":"tabler-"+icon,"file":"tabler-"+icon+".png",
                        "pngBase64":base64.b64encode(image).decode("ascii"),
                        "aliases":{"en":row["english"],"de":row["german"],"ru":row["russian"]},
                        "quizEligible":row["quiz"]=="1",
                        "source":{"name":"Tabler Icons","version":VERSION,"license":"MIT","icon":icon,
                                  "url":"https://github.com/tabler/tabler-icons"}})
    # Keep the pack deterministic and do not overwrite the originals.
    assert len(entries)>=150, f"Insufficient validated supplementary icons: {len(entries)}"
    assert not set(e["symbol"] for e in entries)&set(e["symbol"] for e in original["images"])
    pack={"revision":1,"source":"Tabler Icons "+VERSION,"license":"MIT","licenseText":license_text,
          "images":entries}
    output=json.dumps(pack,ensure_ascii=False,separators=(",",":"))
    assert len(output.encode())<8_000_000
    OUTPUT.write_text(output,encoding="utf-8")
    Path("content/ARTWORK-LICENSE.txt").write_text(
        "Original Lingua pictograms: content/art.json.\n"
        "Supplementary cards: recolored Tabler Icons "+VERSION+", with Lingua backgrounds.\n"
        "Source: https://github.com/tabler/tabler-icons\n\n"+license_text,encoding="utf-8")
    report={"original":len(original["images"]),"supplementary":len(entries),
            "total":len(original["images"])+len(entries),
            "quiz_eligible_supplementary":sum(e["quizEligible"] for e in entries),
            "missing":missing,"rejected":rejected}
    Path("content/art-build-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False))

if __name__=="__main__":
    build()
