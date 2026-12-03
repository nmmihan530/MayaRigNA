# Maya Rigging Tools And Texture Assigner 

-----------------------
Tools that speed up rigging and look development in Autodesk Maya. Each tool gets its own button on the Maya shelf.

| Tool | What it does |
|---|---|
| **Limb Rigger** | Builds an IK/FK arm or leg rig from three selected joints |
| **Texture Assigner** | Reads a folder of exported PBR textures and builds materials with every map plugged into the right input |

### Tech Stack
| Name | VERSION |
|---|---|
| Autodesk Maya | 2025 or newer (the tools use PySide6) |
| Python | 3 (the version that comes with Maya) |
| PySide6 | the version that comes with Maya |
| Arnold (MtoA) | optional; used by the Texture Assigner when it is loaded |

## Project Structure

```
MayaRiggingTools/
├── install.mel                  drag into Maya to add the shelf buttons
├── src/mayaRiggingTools/
│   ├── Core/
│   │   ├── mayaUtilites.py      shared helpers: controllers, curve shapes, vector math
│   │   └── mayaWidget.py        QMayaWidget, the base class for every tool window
│   └── tools/
│       ├── limbRigger.py        Limb Rigger tool
│       └── textureAssigner.py   Texture Assigner tool
├── assets/icons/                shelf icons (<toolName>.png) and screenshots
├── vendor/mayaSDK/              Maya/PySide6 placeholder files for editor autocomplete only
└── .env                         points the editor's PYTHONPATH at src/ and vendor/mayaSDK
```

- **src**: all the Python code. `Core` holds code shared by every tool, `tools` holds one file per tool.
- **assets**: icons for the shelf buttons. A tool named `limbRigger` uses `assets/icons/limbRigger.png` if it exists, otherwise Maya's default Python icon.
- **vendor**: copies of Maya's Python modules so VS Code can autocomplete `maya.cmds`, `PySide6`, etc. Maya uses its own real modules when the tools run, so these files are never used inside Maya.
- **.env**: with VS Code's `python.terminal.useEnvFile` setting (already in `.vscode/settings.json`), the editor finds the code in `src/` and `vendor/mayaSDK`.
- **install.mel**: the installer.

### How the tools are put together

Every tool follows the same pattern:

1. **A logic class** does the Maya work (e.g. `LimbRigger`, `TextureAssigner`). When the user does something wrong, it raises its own exception with a readable message.
2. **A window class** builds the UI and calls the logic class. It inherits from `QMayaWidget` and shows any of those exceptions in an error popup.
3. **`QMayaWidget`** places the window inside Maya's main window, so it stays on top of Maya. It also closes any copy of the same tool that is already open, so clicking the shelf button twice never gives you two windows.
4. **The last line** of each tool file opens the window, so the shelf button only has to run the file.

## How to install

1. Download or clone this repository anywhere on your computer.
2. Open Maya and pick the shelf tab you want the buttons on.
3. Drag `install.mel` from your file browser into the Maya viewport.

A button for each tool appears on the current shelf. Each button adds this project's `src` folder to Maya's Python path and runs the tool, so nothing has to be copied into Maya's scripts folder.

To update, pull the latest changes and click the shelf button again; you don't need to reinstall or restart Maya. Only drag `install.mel` in again when a new tool has been added. Keep the repository in the same place after installing, because the shelf buttons point to that folder.

### Adding a new tool

1. Create `src/mayaRiggingTools/tools/<toolName>.py`, following the pattern above, and end it by showing its window.
2. Optionally add an icon at `assets/icons/<toolName>.png`.
3. Add `AddPluginToShelf("<toolName>", "<Button Label>");` to the bottom of `install.mel` and drag it into Maya again.

## Limb Rigger

![Limb Rigger UI](assets/icons/screenCaptures/limbRiggerUI.png)

Builds a complete IK/FK limb rig (arm or leg) from a chain of three joints.

### How to use

1. Click the **Limb Rigger** shelf button.
2. In the viewport or Outliner, select the **root**, **middle** and **end** joint of the limb, in that order (e.g. shoulder, elbow, wrist). They must be a direct parent → child → grandchild chain.
3. Click **<<<**. The joint names appear in the **joints** field. If the selection is wrong, a popup explains why.
4. Type a **name base**, e.g. `L_arm`. It may contain letters and `_`, followed by numbers.
5. Click **Rig Limb**.

### What it builds

| Part | Name | What it does |
|---|---|---|
| FK controls | `ac_<joint>` (in `ac_<joint>_grp`) | Circle controls, one per joint, parented in a chain |
| IK end control | `ac_ik_<endJoint>` | Box control that moves the IK handle and rotates the end joint |
| Pole vector | `ac_ik_<midJoint>` | Locator that aims the middle joint (elbow/knee), placed out in front of the limb |
| IK handle | `ikHandle_<nameBase>` | Rotate-plane IK from the root to the end joint |
| IK/FK switch | `<nameBase>_ikfk_blend` | Plus-shaped control with one **ikfk_blend** attribute (0 = FK, 1 = IK) |
| Rig group | `<nameBase>_rig_grp` | Holds all of the above |

Slide **ikfk_blend** to switch between FK and IK. It blends the IK handle and the end joint's rotation, and shows only the controls for the mode you are in.

## Texture Assigner

Takes a folder of textures exported from Substance Painter (or any tool that names its maps the same way) and creates one material per texture set, with each map connected to the right input and color space.

### How to use

1. Select the meshes you want to texture (optional, see step 5).
2. Click the **Texture Assigner** shelf button.
3. Click **Browse...** and pick the folder your textures are in.
4. Check the **found textures** list. Each line is one material and the maps found for it. Files the tool doesn't recognize are listed as `(skipped)`.
5. Leave **Assign to selected objects** checked to give the selected meshes the new materials:
   - With **one** texture set, every selected mesh gets that material.
   - With **several** texture sets, each mesh gets the material whose name is part of the mesh's name (e.g. `Body_geo` gets `Body`).
6. Click **Create Materials**. Press **Ctrl+Z** once to undo everything the tool made.

### Naming your textures

The tool works out the material and map type from the filename: `<MaterialName>_<MapType>.<ext>`. `-`, `.` or a space also work instead of `_`, and capital letters don't matter.

| Map type | Recognized names | Connected to | Color space |
|---|---|---|---|
| Base color | `BaseColor`, `Base_Color`, `Albedo`, `Diffuse`, `Color`, `Col` | `baseColor` | sRGB |
| Roughness | `Roughness`, `Rough` | `specularRoughness` | Raw |
| Metalness | `Metallic`, `Metalness`, `Metal` | `metalness` | Raw |
| Normal | `Normal`, `NormalGL`, `Normal_OpenGL`, `Nrm` | `normalCamera`, through a `bump2d` node set to Tangent Space Normals | Raw |
| Height | `Height`, `Displacement`, `Disp` | a `displacementShader` on the shading group | Raw |
| Emission | `Emissive`, `Emission` | `emissionColor` (and turns `emission` on) | sRGB |
| Opacity | `Opacity`, `Alpha` | `opacity` | Raw |

Example: `Body_BaseColor.png`, `Body_Roughness.png` and `Body_Normal.png` become one material, `Body_mtl` (shading group `Body_SG`), with three maps connected. To accept more names, add them to `MAP_KEYWORDS` at the top of `textureAssigner.py`.

- **Supported files:** `.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.exr`, `.tga`, `.tx`
- **UDIMs:** files like `Body_BaseColor.1001.png` are detected, and the texture node is set to UDIM tiling so Maya loads every tile.
- **Shader:** `aiStandardSurface` if Arnold is loaded, otherwise Maya's built-in `standardSurface`.

### Arnold displacement padding

When a material has a height map and Arnold is loaded, every mesh the tool assigns it to gets its **Bounds Padding** (`aiDispPadding`) set to `0.499992132`. You'll find it under Arnold > Displacement Attributes on the mesh's shape node. To use a different value, change `DISPLACEMENT_PADDING` at the top of `textureAssigner.py`. This only happens for meshes the tool assigns itself; meshes you assign by hand afterwards need it set by hand.

### Things to know

- **DirectX normal maps** (`_Normal_DirectX`) are skipped because their green channel is flipped. Export OpenGL normal maps instead.
- **Ambient occlusion maps** (`_AO`) are skipped because these shaders have no input for them.
- **Displacement** uses Maya's default scale, which is often too strong. Lower the `scale` on the `<material>_displacement` node.
- **Opacity in Arnold** also needs **Opaque** turned off on the mesh's shape node (Arnold section).
