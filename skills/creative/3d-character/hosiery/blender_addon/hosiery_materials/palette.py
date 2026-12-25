"""Color-calibrated artist presets, packed image IO and periodic textile sampling."""
from functools import lru_cache
from pathlib import Path
import hashlib
import struct
import tempfile
import zlib

import bpy
import numpy as np


ASSETS = Path(__file__).parent / "assets"
SKINS = {"black": (229, 170, 164), "white": (228, 167, 162)}
DYES = {"black": (27, 25, 31), "white": (246, 246, 249)}
LAYER_DEFAULTS = {
    "black": {"zone_detail": .76, "grazing_cover": .70},
    "white": {"zone_detail": .52, "grazing_cover": .46},
}
DENIER_STEP = 10
DENIERS = tuple(range(DENIER_STEP, 151, DENIER_STEP))


def _density_exponent(denier, at_20, at_40):
    """Scale optical depth through the 20D, 40D and 60D visual anchors."""
    if denier <= 20:
        return at_20 * (denier / 20)
    if denier <= 40:
        return at_40 - (40 - denier) / 20 * (at_40 - at_20)
    # At 60D the reference has unit optical depth. Continue the same slope
    # above 60D, so skin transmission approaches zero gradually.
    return 1.0 + (denier - 60) / 20 * (1.0 - at_40)


EXPONENT = {
    color: {d: _density_exponent(d, at_20, at_40) for d in DENIERS}
    for color, (at_20, at_40) in {"black": (.32, .64), "white": (.235, .56)}.items()
}
SHEENS = {
    "oil": ("oil.png", (.226, .209, .214), .63),
    "soft": ("soft.png", (.055, .060, .074), .80),
    "matte": (None, (0., 0., 0.), .80),
}


def linear(x):
    x = np.asarray(x, dtype=np.float32) / 255.
    return np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)


def srgb(x):
    x = np.clip(x, 0., 1.)
    return np.rint(255 * np.where(x <= .0031308, 12.92*x, 1.055*x**(1/2.4)-.055)).astype(np.uint8)


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind+data)&0xffffffff)


def encode(rgb):
    """RGB8, bottom-up (Blender UV convention) -> portable sRGB/normal PNG."""
    h,w = rgb.shape[:2]
    encoder = zlib.compressobj(5)
    blocks = []
    for row in rgb[::-1]:
        sub = row.copy()
        sub[1:] -= row[:-1]
        blocks.append(encoder.compress(b"\x01" + sub.tobytes()))
    blocks.append(encoder.flush())
    header = struct.pack(">IIBBBBB", w,h,8,2,0,0,0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",header) + chunk(b"IDAT",b"".join(blocks)) + chunk(b"IEND",b"")


@lru_cache(maxsize=5)
def raw_asset(filename):
    # Read as data to recover the original encoded RGB independently of the
    # current scene's view transform. Never relabel an image already in use.
    im = bpy.data.images.load(str(ASSETS/filename), check_existing=False)
    try:
        im.colorspace_settings.name = "Non-Color"
        w,h = im.size[:]
        data = np.empty(w*h*4,np.float32)
        im.pixels.foreach_get(data)
        return np.rint(255*data.reshape(h,w,4)[:,:,:3]).astype(np.uint8)
    finally:
        bpy.data.images.remove(im)


def packed_image(label, payload, is_normal=False):
    key = hashlib.sha256(payload).hexdigest() + (":normal" if is_normal else ":color")
    for im in bpy.data.images:
        if im.get("hosiery_data") == key and im.packed_file:
            return im
    with tempfile.TemporaryDirectory(prefix="blender-hosiery-") as temp:
        path = Path(temp)/"texture.png"
        path.write_bytes(payload)
        im = bpy.data.images.load(str(path),check_existing=False)
        try:
            im.name = label
            im.colorspace_settings.name = "Non-Color" if is_normal else "sRGB"
            im.pack()
            im.filepath_raw = "//"+im.name+".png"
            im["hosiery_data"] = key
            return im
        except Exception:
            bpy.data.images.remove(im)
            raise


def asset_image(filename):
    return packed_image("Hosiery "+Path(filename).stem,(ASSETS/filename).read_bytes(),filename=="knit-normal.png")


def transform(rgb, color, denier, skin, zone_depth=1.0):
    dye = linear(DYES[color])
    original_skin = linear(SKINS[color])
    vector = original_skin-dye
    base = linear(rgb)
    # Invert the reference dye/skin mix. The small orthogonal residual is
    # the original yarn variation and is attenuated as coverage decreases.
    t60 = np.clip(np.sum((base-dye)*vector,axis=-1,keepdims=True)/np.dot(vector,vector), .004, .98)
    t = t60 ** (EXPONENT[color][denier] * zone_depth)
    residual = base-dye-vector*t60
    return srgb(dye+(linear(skin)-dye)*t+residual*((1-t)/(1-t60)))


def zone_depth(rows, columns, detail):
    """Optical depth at the cuffs, thigh, knee front/back, and calf."""
    front = (.5 - .5 * np.cos(2 * np.pi * columns)) ** 2
    back = (.5 + .5 * np.cos(2 * np.pi * columns)) ** 2

    def band(center, width):
        return np.exp(-.5 * ((rows - center) / width) ** 2)

    delta = (
        .46 * band(.94, .060)
        - .20 * band(.78, .090)
        + band(.60, .054) * (.36 * back - .38 * front)
        - .13 * band(.43, .095) * front
        + .39 * band(.095, .102)
    )
    return 1.0 + detail * delta[..., None]


@lru_cache(maxsize=5)
def swatch(color, denier, skin, detail=0.0):
    base = raw_asset(color+"-60.png")
    if denier == 60 and tuple(skin)==SKINS[color] and not detail:
        return base
    height, width = base.shape[:2]
    u = (np.arange(width, dtype=np.float32) + .5) / width
    v = (np.arange(height, dtype=np.float32) + .5)[:, None] / height
    rgb = np.empty_like(base)
    for y in range(0,len(base),128):
        depth = zone_depth(v[y:y+128], u, detail) if detail else 1.0
        rgb[y:y+128] = transform(base[y:y+128],color,denier,skin,depth)
    return rgb


def canonical_images(color, denier, skin, detail=0.0):
    if denier == 60 and tuple(skin)==SKINS[color] and not detail:
        im = asset_image(color+"-60.png")
    else:
        im = packed_image(f"Hosiery {color} {denier}D",encode(swatch(color,denier,tuple(skin),detail)))
    return im, asset_image("knit-normal.png")


def bilinear(im, u, v):
    h,w = im.shape[:2]
    x,y = (u%1.)*w-.5,(v%1.)*h-.5
    i,j = np.floor(x).astype(np.int32),np.floor(y).astype(np.int32)
    a,b = (x-i)[:,None],(y-j)[:,None]
    return ((1-b)*((1-a)*im[j%h,i%w]+a*im[j%h,(i+1)%w])
            + b*((1-a)*im[(j+1)%h,i%w]+a*im[(j+1)%h,(i+1)%w]))


@lru_cache(maxsize=1)
def normal_mips():
    # The archived 4K atlas repeats exactly every 256 x 64 pixels.
    arr = raw_asset("knit-tile.png").astype(np.float32)/127.5-1.
    levels = [arr]
    while min(arr.shape[:2])>=2:
        h,w = arr.shape[:2]
        arr = arr.reshape(h//2,2,w//2,2,3).mean(axis=(1,3))
        levels.append(arr)
    return levels
