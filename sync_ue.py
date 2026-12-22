import unreal as u, os, json, time, traceback, re
from pathlib import Path

base = Path(os.environ["LOCALAPPDATA"]) / "BlendRelay" / "sync"
base.mkdir(parents=True, exist_ok=True)
project = os.path.normcase(
    os.path.abspath(
        u.Paths.convert_relative_path_to_full(u.Paths.get_project_file_path())
    )
)
import runpy

extra = runpy.run_path(str(Path(__file__).resolve().parent / "sync_ue_extra.py"))
active = base.parent / ("ue5-" + str(os.getpid())) / "active"
active.parent.mkdir(exist_ok=True)
last = 0


def tick(dt):
    global last
    if time.monotonic() - last < 1:
        return
    last = time.monotonic()
    try:
        active.write_text(project, encoding="utf8")
        if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
            return
        for p in base.glob("*.json"):
            if not re.fullmatch("S[MK]_[A-Za-z0-9_]+_[a-f0-9]{12}", p.stem):
                continue
            j = json.loads(p.read_bytes())
            if j["project"] != project:
                continue
            ack = p.with_suffix(".ack")
            if ack.exists() and ack.read_text().startswith(j["rev"]):
                continue
            try:
                dst = "/Game/BlendRelay"
                path = dst + "/" + p.stem
                lib = u.EditorAssetLibrary
                existing = lib.does_asset_exist(path)
                if existing and not p.with_suffix(".owned").exists():
                    raise RuntimeError("Existing asset not owned by bridge")
                t = u.AssetImportTask()
                opt = u.FbxImportUI()
                opt.import_materials = not existing
                opt.import_textures = False
                skeletal = p.stem.startswith("SK_")
                opt.import_as_skeletal = skeletal
                if skeletal:
                    u.SystemLibrary.execute_console_command(
                        None, "Interchange.FeatureFlags.Import.FBX 0"
                    )
                    opt.set_editor_property(
                        "automated_import_should_detect_type", False
                    )
                    opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
                    opt.import_animations = False
                    opt.create_physics_asset = False
                    opt.override_animation_name = p.stem + "_Anim"
                    opt.anim_sequence_import_data.set_editor_property(
                        "animation_length",
                        u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
                    )
                    if existing:
                        opt.skeleton = u.load_asset(path).get_editor_property(
                            "skeleton"
                        )
                opt.static_mesh_import_data.combine_meshes = True
                for k, v in dict(
                    filename=str(p.with_suffix(".fbx")),
                    destination_path=dst,
                    destination_name=p.stem,
                    automated=True,
                    save=True,
                    replace_existing=True,
                    replace_existing_settings=False,
                    options=opt,
                ).items():
                    t.set_editor_property(k, v)
                u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
                if not any(
                    str(x).split(".")[0] == path for x in t.imported_object_paths
                ):
                    raise RuntimeError(str(t.imported_object_paths))
                p.with_suffix(".owned").touch()
                if skeletal and j.get("has_animation", True):
                    anim = u.AssetImportTask()
                    settings = u.FbxImportUI()
                    settings.set_editor_property(
                        "automated_import_should_detect_type", False
                    )
                    settings.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
                    settings.import_mesh = False
                    settings.import_animations = True
                    settings.skeleton = u.load_asset(path).get_editor_property(
                        "skeleton"
                    )
                    settings.anim_sequence_import_data.set_editor_property(
                        "animation_length",
                        u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
                    )
                    for k, v in dict(
                        filename=str(p.with_suffix(".fbx")),
                        destination_path=dst,
                        destination_name=p.stem + "_Anim",
                        automated=True,
                        save=True,
                        replace_existing=True,
                        options=settings,
                    ).items():
                        anim.set_editor_property(k, v)
                    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([anim])
                    if not any(
                        str(x).split(".")[0] == path + "_Anim"
                        for x in anim.imported_object_paths
                    ):
                        raise RuntimeError(str(anim.imported_object_paths))
                extra["apply"](u.load_asset(path), j.get("materials", []), path)
                msg = "OK " + path
            except Exception:
                msg = traceback.format_exc()
                u.log_error(msg)
            ack.write_text(j["rev"] + " " + msg, encoding="utf8")
            break
    except Exception:
        (base / "ue.log").write_text(traceback.format_exc())


handle = u.register_slate_post_tick_callback(tick)
