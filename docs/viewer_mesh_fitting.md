# Fitting meshes to the SVJ in the viewer

The viewer can line a glTF up with the physics data part by part, then save both files:

1. Drop the SVJ and its `.glb` files on the viewer, open the **Meshes** tab.
2. Select a part — click it in 3D or pick it in the node tree (a part is one glTF node; *whole asset* moves the file as a unit). **▲ Parent** climbs the hierarchy, 👁 / **Isolate** help to see what you are moving.
3. Move or rotate it with the gizmo (G / R / S), by typing exact local values, or with the keys: arrows = SAE X/Y, PgUp / PgDn = Z, **Alt** rotates, **Shift** ×10 (step 0.1 – 100 mm). **Snap to** puts the part's centre or origin exactly on any SVJ point (a hardpoint, a spring mount, the CG), which is the quick way to fit a wheel or an upright. Ctrl+Z undoes every edit.
4. **Save SVJ + GLB** writes the corrected `.svj.json` and one `.glb` per changed file. Only the glTF node transforms are rewritten (`matrix` nodes become translation/rotation/scale); geometry, materials and textures are copied byte for byte. A whole-asset offset is baked into the GLB and removed from the SVJ, so the saved pair needs no viewer-specific data. Hardpoint edits made in the other tabs are saved in the same SVJ.

The mesh is assumed to be in metres and in the viewer's glTF frame (Y up, −Z forward); fitting moves the mesh to the physics data, it never rescales it.
