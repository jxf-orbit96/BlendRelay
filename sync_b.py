import bpy, os, time, re, uuid, json, traceback
from pathlib import Path
from bpy.app.handlers import persistent

base = Path(os.environ["LOCALAPPDATA"]) / "BlendRelay" / "sync"
base.mkdir(parents=True, exist_ok=True)
import runpy

extra = runpy.run_path(str(Path(__file__).resolve().parent / "sync_b_extra.py"))
dirty = {}
signatures = {}
busy = False
key = "_blendrelay_ue_sync"


def projects():
    for f in base.parent.glob("ue5-*/active"):
        try:
            if time.time() - f.stat().st_mtime < 12:
                p = Path(f.read_text(encoding="utf8"))
                if not p.is_absolute():
                    continue
                if p.is_file():
                    yield os.path.normcase(str(p.resolve()))
        except OSError:
            pass


@persistent
def changed(scene, dg):
    if busy:
        return
    for u in dg.updates:
        o = u.id.original
        if (
            isinstance(o, bpy.types.Object)
            and o.get(key)
            and (u.is_updated_geometry or u.is_updated_transform)
        ):
            dirty[o.name] = time.monotonic() + 0.8


def export(o):
    j = json.loads(o[key])
    if sum(x.get(key) == o[key] for x in bpy.data.objects) > 1:
        raise ValueError("Duplicate link: unlink copy first")
    if not re.fullmatch("S[MK]_[A-Za-z0-9_]+_[a-f0-9]{12}", j["name"]):
        raise ValueError("Invalid link")
    if (
        not (base / (j["name"] + ".link")).is_file()
        or (base / (j["name"] + ".link")).read_text() != o[key]
    ):
        raise ValueError("Local binding missing")
    p = base / j["name"]
    if o.mode == "EDIT":
        o.update_from_editmode()
    rig = o.find_armature()
    j["materials"] = extra["values"](o)
    j["has_animation"] = bool(rig and rig.animation_data and rig.animation_data.action)
    if rig and j["name"].startswith("SK_"):
        extra["rig_export"](o, rig, Path(str(p) + ".new.fbx"))
        publish(p, j)
        return
    dg = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(
        o.evaluated_get(dg), depsgraph=dg, preserve_all_data_layers=True
    )
    tmp = bpy.data.objects.new("SyncMesh", mesh)
    sc = bpy.data.scenes.new("SyncExport")
    try:
        sc.collection.objects.link(tmp)
        tmp.scale = o.scale
        sc.unit_settings.scale_length = bpy.context.scene.unit_settings.scale_length
        with bpy.context.temp_override(scene=sc, view_layer=sc.view_layers[0]):
            sc.view_layers[0].update()
            r = bpy.ops.export_scene.fbx(
                filepath=str(p) + ".new.fbx",
                object_types={"MESH"},
                bake_anim=False,
                apply_scale_options="FBX_SCALE_ALL",
                use_custom_props=False,
            )
            if "FINISHED" not in r:
                raise RuntimeError(str(r))
        publish(p, j)
    finally:
        bpy.data.objects.remove(tmp, do_unlink=True)
        bpy.data.meshes.remove(mesh)
        bpy.data.scenes.remove(sc)


def publish(p, j):
    Path(str(p) + ".new.fbx").replace(p.with_suffix(".fbx"))
    j["rev"] = uuid.uuid4().hex
    p.with_suffix(".tmp").write_text(json.dumps(j))
    p.with_suffix(".tmp").replace(p.with_suffix(".json"))


def tick():
    global busy
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or not o.get(key):
            continue
        rig = o.find_armature()
        action = rig.animation_data.action if rig and rig.animation_data else None
        curves = (
            tuple(
                (
                    c.data_path,
                    c.array_index,
                    tuple(
                        (
                            tuple(k.co),
                            tuple(k.handle_left),
                            tuple(k.handle_right),
                            k.interpolation,
                        )
                        for k in c.keyframe_points
                    ),
                )
                for layer in action.layers
                for strip in layer.strips
                for bag in strip.channelbags
                for c in bag.fcurves
            )
            if action
            else ()
        )
        sig = repr(
            (
                extra["values"](o),
                action.name if action else "",
                curves,
                bpy.context.scene.frame_start,
                bpy.context.scene.frame_end,
            )
        )
        if signatures.get(o[key]) != sig:
            signatures[o[key]] = sig
            dirty[o.name] = time.monotonic() + 0.8
    for name, t in list(dirty.items()):
        if t > time.monotonic():
            continue
        dirty.pop(name)
        o = bpy.data.objects.get(name)
        if o and o.get(key):
            busy = True
            try:
                export(o)
            except Exception:
                (base / "blender.log").write_text(traceback.format_exc())
            finally:
                busy = False
            break
    return 0.35


class Link(bpy.types.Operator):
    bl_idname = "object.blendrelay_sync"
    bl_label = "Link to UE5 / Update"

    def execute(self, c):
        ps = set(projects())
        for o in c.selected_objects:
            if o.type != "MESH":
                continue
            if not o.get(key):
                if len(ps) != 1:
                    self.report({"ERROR"}, "Open exactly one UE project to link")
                    return {"CANCELLED"}
                o[key] = json.dumps(
                    dict(
                        project=next(iter(ps)),
                        name=("SK_" if o.find_armature() else "SM_")
                        + re.sub("[^a-zA-Z0-9_]", "_", o.name)[:32]
                        + "_"
                        + uuid.uuid4().hex[:12],
                    )
                )
                (base / (json.loads(o[key])["name"] + ".link")).write_text(o[key])
            dirty[o.name] = 0
        return {"FINISHED"}


class Stop(bpy.types.Operator):
    bl_idname = "object.blendrelay_unlink"
    bl_label = "Unlink selected"

    def execute(self, c):
        for o in c.selected_objects:
            if key in o:
                del o[key]
        return {"FINISHED"}


class VIEW3D_PT_blendrelay_sync(bpy.types.Panel):
    bl_label = "Blender to UE5"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "UE5"

    def draw(self, c):
        l = self.layout
        l.operator(Link.bl_idname)
        l.operator(Stop.bl_idname)
        if c.object and c.object.get(key):
            j = json.loads(c.object[key])
            if not re.fullmatch("S[MK]_[A-Za-z0-9_]+_[a-f0-9]{12}", j["name"]):
                return
            l.label(text=Path(j["project"]).stem)
            l.label(text=j["name"])
            p = base / j["name"]
            try:
                ack = p.with_suffix(".ack").read_text(encoding="utf8")
                rev = json.loads(p.with_suffix(".json").read_bytes())["rev"]
                l.label(
                    text=(
                        "Pending"
                        if not ack.startswith(rev)
                        else (
                            "Synced" if ack.startswith(rev + " OK") else "Import failed"
                        )
                    )
                )
            except OSError:
                l.label(text="Waiting")


for cls in (Link, Stop, VIEW3D_PT_blendrelay_sync):
    bpy.utils.register_class(cls)
bpy.app.handlers.depsgraph_update_post.append(changed)
bpy.app.timers.register(tick, persistent=True)
