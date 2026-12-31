---
name: oryon-blender-unity
description: "Use to create or fix 3D assets with Blender scripts and import them into Unity with correct scale, rig, shape keys and animation."
---

# Blender to Unity

- Script it, headless, so it can be repeated:
  `blender --background --factory-startup --python tools/blender/build_x.py -- --out out.fbx`
- Never edit originals in `D:\3d`; write to a work folder.
- Apply transforms, use metres, name objects and materials clearly.
- Characters: armature + mesh, deform bones only, no leaf bones. Do not bake space transform on rigged
  meshes. Check shape keys survive export (modifiers cannot be applied over them).
- Animation: one named clip per action; check looping and foot sliding in Unity.
- World props: simple colliders, LODs for heavy meshes (the cottage is about 859k triangles),
  compressed textures.
- After import: zero missing or pink materials, correct height (adult about 1.6 to 1.8 m), grounded,
  console clean. Render a front and side preview and look at it.
