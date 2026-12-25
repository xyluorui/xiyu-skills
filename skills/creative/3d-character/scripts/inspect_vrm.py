#!/usr/bin/env python3
"""Read a VRM/GLB and report bounded structural and image observations."""
import argparse
import base64
import hashlib
import io
import json
import os
import struct
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote_to_bytes, urlparse


def read_glb(raw):
    if len(raw) < 20:
        raise ValueError("GLB header or JSON chunk is missing")
    magic, version, length = struct.unpack_from("<4sII", raw)
    if magic != b"glTF" or version != 2 or length != len(raw):
        raise ValueError("GLB magic, version or declared length is invalid")
    offset, chunks = 12, []
    while offset < len(raw):
        if offset + 8 > len(raw):
            raise ValueError("Truncated GLB chunk header")
        size, kind = struct.unpack_from("<II", raw, offset)
        offset += 8
        if size % 4:
            raise ValueError("GLB chunk length must be aligned to four bytes")
        if offset + size > len(raw):
            raise ValueError("GLB chunk exceeds the file length")
        chunks.append((kind, raw[offset:offset + size]))
        offset += size
    if chunks[0][0] != 0x4E4F534A:
        raise ValueError("The first GLB chunk must be JSON")
    if sum(kind == 0x4E4F534A for kind, _ in chunks) != 1:
        raise ValueError("GLB must contain one JSON chunk")
    if sum(kind == 0x004E4942 for kind, _ in chunks) > 1:
        raise ValueError("GLB contains multiple binary chunks")
    document = json.loads(chunks[0][1].decode("utf-8").rstrip("\x00 "))
    if not isinstance(document, dict):
        raise ValueError("glTF JSON must be an object")
    if document.get("asset", {}).get("version") != "2.0":
        raise ValueError("Expected glTF asset version 2.0")
    binary = next((data for kind, data in chunks if kind == 0x004E4942), b"")
    return document, binary


def valid_index(value, count):
    return type(value) is int and 0 <= value < count


def image_bytes(image, document, binary, directory):
    if "bufferView" in image:
        views = document.get("bufferViews", [])
        index = image["bufferView"]
        if not valid_index(index, len(views)):
            raise ValueError("Image bufferView index is invalid")
        view = views[index]
        offset, size = view.get("byteOffset", 0), view["byteLength"]
        if view.get("buffer", 0) != 0 or offset < 0 or size < 0 or offset + size > len(binary):
            raise ValueError("Image bufferView exceeds the embedded binary buffer")
        return binary[offset:offset + size]
    uri = image.get("uri", "")
    if uri.startswith("data:"):
        header, data = uri.split(",", 1)
        return base64.b64decode(data, validate=True) if ";base64" in header else unquote_to_bytes(data)
    if uri and not urlparse(uri).scheme:
        return (directory / uri).read_bytes()
    raise ValueError("Image has no accessible embedded or local data")


def inspect(path, decode_images):
    raw = path.read_bytes()
    document, binary = read_glb(raw)
    extensions = document.get("extensions", {})
    if "VRMC_vrm" in extensions:
        vrm, version = extensions["VRMC_vrm"], "1"
        mappings = vrm.get("humanoid", {}).get("humanBones", {})
        expressions = vrm.get("expressions", {})
        names = [f"{group}/{name}" for group, items in expressions.items()
                 if isinstance(items, dict) for name in items]
    elif "VRM" in extensions:
        vrm, version = extensions["VRM"], "0"
        mappings = {item["bone"]: item for item in vrm.get("humanoid", {}).get("humanBones", [])}
        names = [item.get("name", "") for item in vrm.get("blendShapeMaster", {}).get("blendShapeGroups", [])]
    else:
        raise ValueError("No VRM extension found")
    nodes = document.get("nodes", [])
    meshes = document.get("meshes", [])
    accessors = document.get("accessors", [])
    materials = document.get("materials", [])
    images = document.get("images", [])
    errors, warnings = [], []
    if not mappings:
        errors.append("No humanoid bone mappings found")
    for name, item in mappings.items():
        if not isinstance(item, dict) or not valid_index(item.get("node"), len(nodes)):
            errors.append(f"Humanoid bone {name} references an invalid node")
    for index, node in enumerate(nodes):
        for child in node.get("children", []):
            if not valid_index(child, len(nodes)):
                errors.append(f"Node {index} references invalid child {child}")
        if "mesh" in node and not valid_index(node["mesh"], len(meshes)):
            errors.append(f"Node {index} references an invalid mesh")
        if "skin" in node and not valid_index(node["skin"], len(document.get("skins", []))):
            errors.append(f"Node {index} references an invalid skin")
    for index, skin in enumerate(document.get("skins", [])):
        if any(not valid_index(joint, len(nodes)) for joint in skin.get("joints", [])):
            errors.append(f"Skin {index} references invalid joint nodes")
    for index, mesh in enumerate(meshes):
        for primitive in mesh.get("primitives", []):
            references = list(primitive.get("attributes", {}).values())
            for morph in primitive.get("targets", []):
                references.extend(morph.values())
            if "indices" in primitive:
                references.append(primitive["indices"])
            if any(not valid_index(value, len(accessors)) for value in references):
                errors.append(f"Mesh {index} references an invalid accessor")
            if "material" in primitive and not valid_index(primitive["material"], len(materials)):
                errors.append(f"Mesh {index} references an invalid material")
    for index, texture in enumerate(document.get("textures", [])):
        references = [texture["source"]] if "source" in texture else []
        for extension in ["EXT_texture_webp", "KHR_texture_basisu"]:
            source = texture.get("extensions", {}).get(extension, {}).get("source")
            if source is not None:
                references.append(source)
        if any(not valid_index(value, len(images)) for value in references):
            errors.append(f"Texture {index} references an invalid image")
    if decode_images:
        try:
            from PIL import Image
        except ImportError as error:
            raise RuntimeError("--decode-images requires Pillow") from error
    image_records = []
    for index, image in enumerate(images):
        record = {"index": index, "name": image.get("name"), "mime_type": image.get("mimeType")}
        try:
            data = image_bytes(image, document, binary, path.parent)
            record.update(bytes=len(data), encoded_sha256=hashlib.sha256(data).hexdigest())
            if decode_images:
                with Image.open(io.BytesIO(data)) as decoded:
                    rgba = decoded.convert("RGBA")
                    record.update(format=decoded.format, width=rgba.width, height=rgba.height,
                                  rgba_sha256=hashlib.sha256(rgba.tobytes()).hexdigest())
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(f"Image {index} could not be inspected: {error}")
            record["error"] = str(error)
        image_records.append(record)
    spring = extensions.get("VRMC_springBone", {})
    if version == "0":
        spring = vrm.get("secondaryAnimation", {})
        collider_groups = spring.get("colliderGroups", [])
        for index, group in enumerate(collider_groups):
            if not valid_index(group.get("node"), len(nodes)):
                errors.append(f"Collider group {index} references an invalid node")
        for index, group in enumerate(spring.get("boneGroups", [])):
            for node in group.get("bones", []):
                if not valid_index(node, len(nodes)):
                    errors.append(f"Spring group {index} references an invalid bone node")
            center = group.get("center", -1)
            if center != -1 and not valid_index(center, len(nodes)):
                errors.append(f"Spring group {index} references an invalid center node")
            for collider_group in group.get("colliderGroups", []):
                if not valid_index(collider_group, len(collider_groups)):
                    errors.append(f"Spring group {index} references an invalid collider group")
    else:
        colliders = spring.get("colliders", [])
        collider_groups = spring.get("colliderGroups", [])
        for index, collider in enumerate(colliders):
            if not valid_index(collider.get("node"), len(nodes)):
                errors.append(f"Collider {index} references an invalid node")
        for index, group in enumerate(collider_groups):
            for collider in group.get("colliders", []):
                if not valid_index(collider, len(colliders)):
                    errors.append(f"Collider group {index} references an invalid collider")
        for index, chain in enumerate(spring.get("springs", [])):
            for joint in chain.get("joints", []):
                if not valid_index(joint.get("node"), len(nodes)):
                    errors.append(f"Spring {index} references an invalid joint node")
            if "center" in chain and not valid_index(chain["center"], len(nodes)):
                errors.append(f"Spring {index} references an invalid center node")
            for group in chain.get("colliderGroups", []):
                if not valid_index(group, len(collider_groups)):
                    errors.append(f"Spring {index} references an invalid collider group")
    if not names:
        warnings.append("No expression names found. Compare with the requested expression scope.")
    return {
        "source": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
        "vrm_version": version, "spec_version": vrm.get("specVersion"), "meta": vrm.get("meta", {}),
        "counts": {"nodes": len(nodes), "meshes": len(meshes), "skins": len(document.get("skins", [])),
                   "materials": len(materials), "images": len(images), "humanoid_mappings": len(mappings),
                   "expressions": len(names), "springs": len(spring.get("springs", spring.get("boneGroups", []))),
                   "colliders": len(spring.get("colliders", spring.get("colliderGroups", [])))},
        "humanoid_mappings": mappings, "expression_names": names, "images": image_records,
        "decoded_images": decode_images, "errors": errors, "warnings": warnings,
        "scope": ["GLB container", "selected node/accessor/material/image references",
                  "spring joint/center/collider references", "VRM inventory", "image data"],
        "review_required": ["mesh appearance and joins", "bone mapping completeness and deformation",
                            "expression motion", "material appearance", "host playback and recording"],
        "ok": not errors,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--decode-images", action="store_true")
    args = parser.parse_args()
    if args.output.resolve() == args.model.resolve():
        parser.error("--output must differ from the model source path")
    try:
        result = inspect(args.model.resolve(), args.decode_images)
        exit_code = 0 if result["ok"] else 1
    except (ValueError, KeyError, TypeError, AttributeError, IndexError, UnicodeError, struct.error) as error:
        result, exit_code = {"ok": False, "errors": [str(error)], "scope": ["input/container inspection"]}, 1
    except (OSError, RuntimeError) as error:
        result, exit_code = {"ok": False, "tool_error": str(error)}, 2
    temporary_path = None
    try:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=args.output.parent, delete=False) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(result, temporary, ensure_ascii=False, indent=2)
            temporary.write("\n")
        os.replace(temporary_path, args.output)
    except OSError as error:
        print(json.dumps({"ok": False, "tool_error": str(error), "exit_code": 2}), file=sys.stderr)
        return 2
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
    print(json.dumps({"ok": result["ok"], "output": str(args.output), "exit_code": exit_code}))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
