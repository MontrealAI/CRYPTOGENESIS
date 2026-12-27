"""Derive a distinct inactive H45 envelope from authenticated stock templates.
No network or host execution. The controller must independently validate
the case, live STOP readback, host identity and authority before delivery.
"""
from hashlib import sha256

STAGE="213aaf9dedc132146cafecd55243ea948b19939f2432532a8a7441c449e9fc28"
WIRE="d2cc0b1a12074021db3536a5e8099cda8b182997034566a985822a11581a8ca9"
SOURCE="7e923d2d4ee54116ff7178149da1d0ef71148144ec2816143fd6b23c95e4fa5a"
BOOT="2d4c076f8032ce6a06f52a5b9fdf5359bb5ec1225811977c80595af225e9e1d8"


def derive(stage, wire):
    if sha256(stage).hexdigest()!=STAGE or sha256(wire).hexdigest()!=WIRE:
        raise ValueError("unexpected boot transport")
    def patch(raw,changes):
        text=raw.decode("ascii")
        for old,new in [
            ("a84960f60de7f2156c7837c1129e3b17ef35ce7df6dd81031a6cec0b182c021a",SOURCE),
            ("b09df1b4969fc5e51d5cfa9b52b6654997c841be51cde82c9d1e859a4b680c55",BOOT),
            ("community-00001-h4-inactive-seat-stage/1","community-00001-h45-inactive-seat-stage/1"),
            *changes]:
            if text.count(old)!=1:
                raise ValueError("ambiguous boot transport")
            text=text.replace(old,new)
        compile(text,"<inactive-h45>","exec")
        return text.encode("ascii")
    installer=patch(stage,[("len(expected) == 26","len(expected) == 32"),
        ("'h4-inactive'","'h45-inactive'"),(".h4-boot-stage-",".h45-boot-stage-")])
    delivery=patch(wire,[(STAGE,sha256(installer).hexdigest()),
        ("len(names)==26","len(names)==32"),("len(files)==32","len(files)==38"),
        ("omega-h4-source-","omega-h45-source-")])
    return installer,delivery
