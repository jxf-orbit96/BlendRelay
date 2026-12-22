import unreal as u


def apply(mesh, values, path):
    if not values:
        return
    skeletal = isinstance(mesh, u.SkeletalMesh)
    slots = mesh.get_editor_property("materials" if skeletal else "static_materials")
    graph = u.MaterialEditingLibrary
    for i, data in enumerate(values[: len(slots)]):
        name = path + "_M" + str(i)
        mat = (
            u.load_asset(name)
            if u.EditorAssetLibrary.does_asset_exist(name)
            else u.AssetToolsHelpers.get_asset_tools().create_asset(
                name.rsplit("/", 1)[1],
                name.rsplit("/", 1)[0],
                u.Material,
                u.MaterialFactoryNew(),
            )
        )
        graph.delete_all_material_expressions(mat)
        for key, prop in [
            ("BaseColor", u.MaterialProperty.MP_BASE_COLOR),
            ("Roughness", u.MaterialProperty.MP_ROUGHNESS),
            ("Metallic", u.MaterialProperty.MP_METALLIC),
        ]:
            color = key == "BaseColor"
            node = graph.create_material_expression(
                mat,
                (
                    u.MaterialExpressionConstant3Vector
                    if color
                    else u.MaterialExpressionConstant
                ),
                -300,
                i * 200,
            )
            node.set_editor_property(
                "constant" if color else "r",
                u.LinearColor(*data[key]) if color else data[key],
            )
            graph.connect_material_property(node, "", prop)
        graph.recompile_material(mat)
        u.EditorAssetLibrary.save_loaded_asset(mat)
        if skeletal:
            slot = slots[i].copy()
            slot.set_editor_property("material_interface", mat)
            slots[i] = slot
        else:
            mesh.set_material(i, mat)
    if skeletal:
        mesh.set_editor_property("materials", slots)
    u.EditorAssetLibrary.save_loaded_asset(mesh)
