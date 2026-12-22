import bpy


def values(obj):
    result = []
    for mat in obj.data.materials:
        node = (
            next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if mat and mat.use_nodes
            else None
        )
        result.append(
            dict(
                BaseColor=list(
                    node.inputs["Base Color"].default_value
                    if node
                    else mat.diffuse_color if mat else (0.8, 0.8, 0.8, 1)
                ),
                Roughness=float(
                    node.inputs["Roughness"].default_value
                    if node
                    else mat.roughness if mat else 0.5
                ),
                Metallic=float(
                    node.inputs["Metallic"].default_value
                    if node
                    else mat.metallic if mat else 0
                ),
            )
        )
    return result


def rig_export(obj, rig, path):
    scene = bpy.context.scene
    prev = scene.frame_current
    selected = list(bpy.context.selected_objects)
    try:
        for item in selected:
            item.select_set(False)
        for item in (obj, rig):
            item.select_set(True)
        result = bpy.ops.export_scene.fbx(
            filepath=str(path),
            use_selection=True,
            object_types={"MESH", "ARMATURE"},
            add_leaf_bones=False,
            bake_anim=True,
            bake_anim_use_all_actions=False,
            bake_anim_use_nla_strips=False,
            bake_anim_simplify_factor=0,
            apply_scale_options="FBX_SCALE_UNITS",
            use_custom_props=False,
        )
        if "FINISHED" not in result:
            raise RuntimeError(str(result))
    finally:
        scene.frame_set(prev)
        for item in (obj, rig):
            item.select_set(False)
        for item in selected:
            item.select_set(True)
