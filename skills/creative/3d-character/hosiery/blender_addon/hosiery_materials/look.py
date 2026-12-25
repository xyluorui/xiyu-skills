"""Blender view-dependent coverage and its portable MToon approximation."""
from functools import lru_cache

import numpy as np

from . import palette


FACING_POWER = 2.35
NATIVE_PREFIX = "Hosiery.Native."
# Preserve longitudinal contrast in the exported lit/shade textures. The
# additive approximation only supplies the remainder of the angle cue.
BLACK_EXPORT_COVER = .40
BLACK_ANGLE_GAIN = .64
VRM_GLOSS_GAIN = {"matte": 0.0, "soft": .62, "oil": .24}
FINISH = {
    "matte": (.72, .23, 0.0),
    "soft": (.49, .32, .10),
    "oil": (.38, .36, .28),
}


@lru_cache(maxsize=3)
def view_maps(color, denier, skin, detail, coverage):
    """Return canonical front color, export base, rim mask and rim amplitude."""
    front_rgb = palette.swatch(color, denier, skin, detail)
    front = palette.linear(front_rgb)
    dye = palette.linear(palette.DYES[color])
    black = color == "black"
    export_cover = coverage * BLACK_EXPORT_COVER if black else coverage
    grazing = front + export_cover * (dye - front)
    base_rgb = palette.srgb(grazing) if black else front_rgb
    # The rim can only add light. For black it restores the warm center
    # from a dark base. For white it restores the ivory at grazing angles.
    difference = np.maximum(front - grazing if black else grazing - front, 0)
    peak = difference.max(axis=(0, 1))
    ratio = np.divide(difference, peak, out=np.ones_like(difference), where=peak > 1e-6)
    # The same UV mask also modulates the highlight in MToon. Keep a soft
    # floor in the densest parts of the stocking, tapering out at zero cover.
    floor = 1.0 - .80 * min(1.0, 4.0 * coverage)
    mask = palette.srgb(floor + (1.0 - floor) * ratio)
    if black:
        # Use a representative texel to set the warm fill. A knee texel
        # should not set the brightness of the highlight all the way down
        # to the ankle, especially in previews with a flatter rim response.
        peak = np.quantile(difference[::8, ::8], .86, axis=(0, 1)) * BLACK_ANGLE_GAIN
    return {"front": front_rgb, "base": base_rgb, "rim": mask}, tuple(map(float, peak))


def configure_mtoon(mtoon, recipe, peak):
    color, finish = recipe["color"], recipe["finish"]
    texture, strength, _ = palette.SHEENS[finish]
    size = 256
    if texture:
        source = palette.raw_asset(texture)
        size = source.shape[0]
    xy = (np.arange(size, dtype=np.float32) + .5) * (2 / size) - 1
    normal_z = np.sqrt(np.maximum(0.0, 1 - xy[None, :]**2 - xy[:, None]**2))
    front = normal_z ** FACING_POWER
    texture_rgb = (front if color == "black" else 1.0 - front)[..., None] * peak
    if texture:
        # A broader specular band on the oil finish, sampled in view space.
        if finish == "oil":
            wide = (np.exp(-.5 * ((xy[None, :] + .17) / .32)**2)
                    * np.exp(-.5 * (xy[:, None] / .80)**2))
            highlight = .52 * palette.linear(source) + .48 * wide[..., None]
        else:
            highlight = palette.linear(source)
        texture_rgb += highlight * strength * VRM_GLOSS_GAIN[finish]

    image = palette.packed_image(
        f"Hosiery {color} angle {recipe['denier']}D",
        palette.encode(palette.srgb(texture_rgb)),
    )
    extension = mtoon.extensions.vrmc_materials_mtoon
    extension.matcap_factor = (1.0, 1.0, 1.0)
    return image


def clear_native(material):
    tree = material.node_tree
    preview_nodes = [node for node in tree.nodes if node.name.startswith(NATIVE_PREFIX)]
    if preview_nodes:
        for node in preview_nodes:
            tree.nodes.remove(node)
        output = tree.nodes.get("Mtoon1Material.CompatibleMaterialOutput")
        if output:
            output.is_active_output = True


def configure_native(material, recipe, front_image, normal_image, uv_name):
    """Keep the MToon export sockets and add a separate Blender surface."""
    tree = material.node_tree

    def new(kind, name, location):
        node = tree.nodes.new(kind)
        node.name = NATIVE_PREFIX + name
        node.label = name
        node.location = location
        return node

    def math_node(operation, name, location, argument):
        node = new("ShaderNodeMath", name, location)
        node.operation = operation
        node.inputs[1].default_value = argument
        return node

    uv = new("ShaderNodeUVMap", "袜面 UV", (410, 230))
    uv.uv_map = uv_name
    texture = new("ShaderNodeTexImage", "部位底色", (650, 230))
    texture.image = front_image
    normal = new("ShaderNodeTexImage", "细纱法线", (650, -500))
    normal.image = normal_image
    bump = new("ShaderNodeNormalMap", "纱纹强度", (920, -480))
    bump.uv_map = uv_name
    bump.inputs["Strength"].default_value = .145 if recipe["color"] == "black" else .20
    tree.links.new(uv.outputs["UV"], texture.inputs["Vector"])
    tree.links.new(uv.outputs["UV"], normal.inputs["Vector"])
    tree.links.new(normal.outputs["Color"], bump.inputs["Color"])

    facing = new("ShaderNodeLayerWeight", "观看角度", (650, -60))
    facing.inputs["Blend"].default_value = .5
    cosine = math_node("SUBTRACT", "正视权重", (880, -55), 0.0)
    cosine.inputs[0].default_value = 1.0
    tree.links.new(facing.outputs["Facing"], cosine.inputs[1])
    falloff = math_node("POWER", "轮廓过渡", (1060, -55), FACING_POWER)
    tree.links.new(cosine.outputs[0], falloff.inputs[0])
    grazing = math_node("SUBTRACT", "侧向权重", (1240, -55), 0.0)
    grazing.inputs[0].default_value = 1.0
    tree.links.new(falloff.outputs[0], grazing.inputs[1])
    factor = math_node("MULTIPLY", "侧向覆盖", (1420, -55), recipe["grazing_cover"])
    tree.links.new(grazing.outputs[0], factor.inputs[0])

    blend = new("ShaderNodeMixRGB", "肤色与纱色", (1620, 245))
    tree.links.new(factor.outputs[0], blend.inputs[0])
    tree.links.new(texture.outputs["Color"], blend.inputs[1])
    blend.inputs[2].default_value = (*palette.linear(palette.DYES[recipe["color"]]), 1)
    shader = new("ShaderNodeBsdfPrincipled", "裤袜表面", (1870, 245))
    roughness, specular, anisotropy = FINISH[recipe["finish"]]
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Specular IOR Level"].default_value = specular
    anisotropic = shader.inputs.get("Anisotropic") or shader.inputs.get("Anisotropic IOR Level")
    if anisotropic:
        anisotropic.default_value = anisotropy
    tree.links.new(blend.outputs[0], shader.inputs["Base Color"])
    tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])

    # A stylized lit floor keeps the color compatible with the surrounding
    # MToon costume. Fade the physical lobe at grazing angles so its Fresnel
    # reflection does not wash out the intended dark nylon edge.
    base = new("ShaderNodeEmission", "底色明度", (1880, -210))
    base.inputs["Strength"].default_value = .83
    tree.links.new(blend.outputs[0], base.inputs["Color"])
    lighting = math_node("MULTIPLY_ADD", "布料受光", (1630, -400), .19)
    lighting.inputs[2].default_value = .08
    tree.links.new(cosine.outputs[0], lighting.inputs[0])
    surface = new("ShaderNodeMixShader", "柔化高光", (2140, 240))
    tree.links.new(lighting.outputs[0], surface.inputs[0])
    tree.links.new(base.outputs[0], surface.inputs[1])
    tree.links.new(shader.outputs["BSDF"], surface.inputs[2])

    # The add-on has renderer-specific outputs inside its MToon group.
    # A generic ALL output loses to those and would hide this surface.
    for index, engine in enumerate(("CYCLES", "EEVEE")):
        output = new("ShaderNodeOutputMaterial", f"Blender 裤袜预览 {engine}", (2380, 245 - 230 * index))
        output.target = engine
        tree.links.new(surface.outputs[0], output.inputs["Surface"])
        output.is_active_output = True
