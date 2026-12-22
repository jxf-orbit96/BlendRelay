# BlendRelay

One-way asset sync from Blender to Unreal Editor on Windows. Link a mesh once, edit it in Blender and watch the asset update in Unreal without placing a new actor.

**Experimental.** Targets Blender 5.3.1 and UE 5.9. The standalone exporter passed a background cube export on Blender 5.3.1. The isolated Unreal listener still needs end-to-end validation. Start in a disposable project.

## Run for one session

1. Download and extract the repository. Keep all four Python files together. Use a local directory you trust.
2. Enable Python Editor Script Plugin and Editor Scripting Utilities in Unreal Editor. Restart the editor, open a saved project and use **File → Execute Python Script** to run sync_ue.py once.
3. In Blender open the Python Console (Shift+F4). Replace the example path and run

       import runpy; relay = runpy.run_path(r"D:\BlendRelay\sync_b.py")

4. With exactly one listening Unreal project open, select a mesh in Object Mode. Open the 3D View sidebar (N), then **UE5 → Link to UE5 / Update**. Look under /Game/BlendRelay in the Content Browser. Drag the asset into a level yourself.
5. Edit a vertex, return to Object Mode and pause. Check that the panel reads **Synced** and the same asset updates. Use **Unlink selected** before duplicating linked objects. Restart both editors to stop the listeners.

## Scope and safeguards

- Static meshes use evaluated geometry. Skinned meshes export with their armature. The current Action is baked over the scene frame range. No multi-Action export or level transform sync.
- Material slots use constant base color, metallic and roughness. Textures and procedural graphs are not transferred.
- Use source control. Imports save automatically and rebuild generated materials. Keep the generated asset folder dedicated to this tool. Skeletal import disables Interchange FBX for the editor session. Imports pause during Play in Editor.
- FBX files, manifests, local ownership markers and logs live in %LOCALAPPDATA%\BlendRelay\sync. Keep this directory private and retain it between sessions. Linked objects store the project path. Unlink before sharing a blend file.
- If stuck on Pending, check the project path and editor Output Log. For Import failed inspect the matching .ack file. For export errors check blender.log. Redact personal paths before reporting issues.

## Contributing

Include editor versions, a minimal reproduction and expected vs actual results. Useful tests include skeletal reimport, animation duration changes and repeated edits to material constants.

MIT licensed. Independent project, unaffiliated with Blender or Epic Games.
