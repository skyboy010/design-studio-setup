"""SketchUp 2024 x64 standalone C API: validated box manifest -> editable SKP.
Only load the installed host library by absolute path; no plug-in or GUI required.
"""
import ctypes as c
import json
import math
import os
import re
import uuid

Ref = c.c_void_p
N = c.c_size_t
P = c.byref
Point = c.c_double * 3
Color = c.c_ubyte * 4
FACES = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
         (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))


def read_manifest(path):
    if path.stat().st_size > 4_000_000:
        raise ValueError("input.json is too large")
    obj = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(obj, dict) or set(obj) != {"boxes", "units"} or obj["units"] != "mm":
        raise ValueError('Expected {"units":"mm", "boxes":[...]}')
    boxes = obj["boxes"]
    if not isinstance(boxes, list) or not 1 <= len(boxes) <= 2000:
        raise ValueError("Expected 1 to 2000 boxes")
    names = set()
    for b in boxes:
        if not isinstance(b, dict) or set(b) != {"name", "origin", "size", "color"}:
            raise ValueError("Each box requires name, origin, size and color")
        name = b["name"]
        if not isinstance(name, str) or not name.strip() or len(name) > 120 or not name.isprintable() or name in names:
            raise ValueError("Each box requires a unique, printable name of 1–120 characters")
        names.add(name)
        for attr in ("origin", "size"):
            triplet = b[attr]
            if not isinstance(triplet, list) or len(triplet) != 3 or any(
                type(x) not in (float, int) or not math.isfinite(x) or abs(x) > 1e7 or
                (attr == "size" and x < 1) for x in triplet
            ):
                raise ValueError(f"{attr}: expected 3 finite numbers in mm; min. size 1 mm, limit 10 km")
        if not isinstance(b["color"], str) or not re.fullmatch("#[0-9A-Fa-f]{6}", b["color"]):
            raise ValueError("color must be #RRGGBB")
    return boxes


def points(b):
    x, y, z = b["origin"]
    u, v, w = b["size"]
    return [(X, Y, Z) for Z in (z, z+w) for X, Y in ((x, y), (x+u, y), (x+u, y+v), (x, y+v))]


class API:
    def __init__(self, dll):
        self.lib = c.CDLL(str(dll))
        for fn in ("SUInitialize", "SUTerminate"):
            getattr(self.lib, fn).restype = None
        self.lib.SUGroupToDrawingElement.restype = Ref
        self.lib.SUGroupToDrawingElement.argtypes = [Ref]

    def call(self, name, *args):
        result = getattr(self.lib, name)(*args)
        if result:
            raise RuntimeError(f"{name}: SUResult {result}")

    def ref(self, name, *args):
        out = Ref()
        self.call(name, *args, P(out))
        if not out:
            raise RuntimeError(f"{name}: empty reference")
        return out

    def count(self, name, *args):
        out = N()
        self.call(name, *args, P(out))
        return out.value

    def material(self, model, hex_value):
        ref = self.ref("SUMaterialCreate")
        self.call("SUMaterialSetName", ref, ("Finish " + hex_value).encode())
        self.call("SUMaterialSetColor", ref, P(Color(*bytes.fromhex(hex_value[1:]), 255)))
        self.call("SUModelAddMaterials", model, N(1), P(ref))
        return ref

    def units(self, model, write=False):
        manager = self.ref("SUModelGetOptionsManager", model)
        provider = self.ref("SUOptionsManagerGetOptionsProviderByName", manager, b"UnitsOptions")
        value = self.ref("SUTypedValueCreate")
        try:
            for key, desired in ((b"LengthFormat", 0), (b"LengthUnit", 2), (b"LengthPrecision", 1)):
                if write:
                    self.call("SUTypedValueSetInt32", value, c.c_int32(desired))
                    self.call("SUOptionsProviderSetValue", provider, key, value)
                else:
                    self.call("SUOptionsProviderGetValue", provider, key, P(value))
                    current = c.c_int32()
                    self.call("SUTypedValueGetInt32", value, P(current))
                    if current.value != desired:
                        raise RuntimeError(f"Unexpected {key!r}: {current.value}")
        finally:
            self.call("SUTypedValueRelease", P(value))

    def box(self, entities, box, material):
        group = self.ref("SUGroupCreate")
        self.call("SUEntitiesAddGroup", entities, group)
        self.call("SUGroupSetName", group, box["name"].encode("utf-8"))
        elem = Ref(self.lib.SUGroupToDrawingElement(group))
        self.call("SUDrawingElementSetMaterial", elem, material)
        contents = self.ref("SUGroupGetEntities", group)
        geom = self.ref("SUGeometryInputCreate")
        try:
            vertices = (Point * 8)(*(Point(*(i / 25.4 for i in p)) for p in points(box)))
            self.call("SUGeometryInputSetVertices", geom, N(8), vertices)
            for face in FACES:
                loop = self.ref("SULoopInputCreate")
                try:
                    for vertex in face:
                        self.call("SULoopInputAddVertexIndex", loop, N(vertex))
                    self.call("SUGeometryInputAddFace", geom, P(loop), P(N()))
                finally:
                    if loop:
                        self.call("SULoopInputRelease", P(loop))
            self.call("SUEntitiesFill", contents, geom, c.c_bool(True))
        finally:
            self.call("SUGeometryInputRelease", P(geom))

    def camera(self, model, boxes):
        camera = self.ref("SUModelGetCamera", model)
        axes = list(zip(*(p for b in boxes for p in points(b))))
        center = [(max(a) + min(a)) / (2 * 25.4) for a in axes]
        span = max(max(a) - min(a) for a in axes) / 25.4
        eye = [x + delta*span for x, delta in zip(center, (1.2, -1.65, 1.05))]
        self.call("SUCameraSetOrientation", camera, P(Point(*eye)), P(Point(*center)), P(Point(0, 0, 1)))

    def save(self, path, boxes):
        model = self.ref("SUModelCreate")
        try:
            self.units(model, write=True)
            entities = self.ref("SUModelGetEntities", model)
            materials = {}
            for box in boxes:
                key = box["color"].upper()
                if key not in materials:
                    materials[key] = self.material(model, key)
                self.box(entities, box, materials[key])
            self.camera(model, boxes)
            self.call("SUModelSaveToFile", model, str(path).encode("utf-8"))
        finally:
            self.call("SUModelRelease", P(model))

    def verify(self, path, expected):
        model = Ref()
        self.call("SUModelCreateFromFile", P(model), str(path).encode("utf-8"))
        try:
            self.units(model)
            entities = self.ref("SUModelGetEntities", model)
            n = self.count("SUEntitiesGetNumGroups", entities)
            if n != expected:
                raise RuntimeError(f"Reopen: expected {expected} groups; found {n}")
            refs = (Ref * n)()
            count = N()
            self.call("SUEntitiesGetGroups", entities, N(n), refs, P(count))
            if count.value != n:
                raise RuntimeError("Reopen: incomplete group traversal")
            for ref in refs:
                contents = self.ref("SUGroupGetEntities", Ref(ref))
                if self.count("SUEntitiesGetNumFaces", contents) != 6 or self.count("SUEntitiesGetNumEdges", contents, c.c_bool(False)) != 12:
                    raise RuntimeError("Reopen: expected six welded faces and twelve edges per box")
            return {"groups": n, "faces": n*6, "edges": n*12, "units": "mm",
                    "materials": self.count("SUModelGetNumMaterials", model)}
        finally:
            self.call("SUModelRelease", P(model))


def diagram(boxes):
    """Axonometric review drawing from box coordinates; not a rendered viewport."""
    def project(pt):
        x, y, z = pt
        return (0.84*x + 0.54*y, 0.28*x - 0.44*y - 0.85*z)

    def depth(b):
        x, y, z = [p + q/2 for p, q in zip(b["origin"], b["size"])]
        return 0.54*x - 0.84*y + 0.62*z

    projected = [[project(p) for p in points(b)] for b in boxes]
    xx, yy = zip(*(p for block in projected for p in block))
    s = min(1040 / (max(xx)-min(xx)), 640 / (max(yy)-min(yy)))
    dx, dy = 600 - s*(max(xx)+min(xx))/2, 380 - s*(max(yy)+min(yy))/2
    items = ['<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800" viewBox="0 0 1200 800">',
             '<rect width="1200" height="800" fill="#F3F3F0"/>',
             '<g stroke="#243638" stroke-opacity=".4" stroke-width=".8" stroke-linejoin="round">']
    # Resolve visible occlusions for typical architectural layouts, falling back
    # to a depth order where boxes overlap or form cyclic dependencies.
    order = sorted(range(len(boxes)), key=lambda i: depth(boxes[i]))
    if len(boxes) <= 384:
        bounds = [(b["origin"], [v+t for v, t in zip(b["origin"], b["size"])]) for b in boxes]
        ranges = [(min(u), max(u), min(v), max(v)) for u,v in (zip(*p) for p in projected)]
        before = [set() for _ in boxes]
        for i, (a, b) in enumerate(bounds):
            left, right, top, bottom = ranges[i]
            for j, (c0, d) in enumerate(bounds):
                l2, r2, t2, b2 = ranges[j]
                if i == j or right <= l2 or bottom <= t2 or r2 <= left or b2 <= top:
                    continue
                if b[0] <= c0[0] or a[1] >= d[1] or b[2] <= c0[2]:
                    if not (a[0] >= d[0] or b[1] <= c0[1] or a[2] >= d[2]):
                        before[j].add(i)
        done = set()
        resolved = []
        while order:
            i = next((i for i in order if before[i] <= done), order[0])
            order.remove(i)
            done.add(i)
            resolved.append(i)
        order = resolved
    for i in order:
        color = bytes.fromhex(boxes[i]["color"][1:])
        pts = [f"{dx+x*s:.2f},{dy+y*s:.2f}" for x,y in projected[i]]
        for face, shade in ((FACES[2], .91), (FACES[3], .74), (FACES[1], 1.0)):
            fill = bytes(round(v*shade) for v in color).hex()
            coords = " ".join(pts[idx] for idx in face)
            items.append(f'<polygon fill="#{fill}" points="{coords}"/>')
    items.append('</g><path d="M45 736 H1155" stroke="#B4BCBA"/>')
    items.append('<g fill="#284547" font-family="Segoe UI, sans-serif" font-size="15">')
    items.append('<text x="45" y="768" letter-spacing="2">STUDIO   /   AXONOMETRIC STUDY</text>')
    items.append(f'<text x="1155" y="768" text-anchor="end">{len(boxes)} GROUPS   ·   MM   /   NOT TO SCALE</text></g></svg>')
    return "\n".join(items)


def build(job, dll):
    output = job / "design.skp"
    preview = job / "preview.svg"
    if any(p.exists() or p.is_symlink() for p in (output, preview)):
        raise FileExistsError("Output exists. Use a fresh job directory.")
    boxes = read_manifest(job / "input.json")
    if os.name != "nt" or c.sizeof(Ref) != 8 or not dll.is_file():
        raise RuntimeError("SketchUp x64 (with SketchUpAPI.dll) and 64-bit Python on Windows required")
    stage = job / ("_stage-" + uuid.uuid4().hex + ".skp")
    with os.add_dll_directory(str(dll.parent)):
        api = API(dll)
        api.lib.SUInitialize()
        try:
            api.save(stage, boxes)
            checked = api.verify(stage, len(boxes))
        finally:
            api.lib.SUTerminate()
    # Windows rename refuses to replace an output created while SketchUp was saving.
    stage.rename(output)
    with preview.open("x", encoding="utf-8") as f:
        f.write(diagram(boxes))
    return {"ok": True, "engine": "SketchUp C API", "model": str(output),
            "outputs": [output.name, preview.name], "bytes": output.stat().st_size, "verified": checked}
