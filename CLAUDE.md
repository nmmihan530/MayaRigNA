# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A set of Autodesk Maya rigging tools written in Python (`maya.cmds`, OpenMaya API 1.0, PySide6). The code only runs inside Maya's Python interpreter: there is no build step, test suite, linter config, or standalone entry point. Verify changes by running the tool in Maya.

## Running / installing

- **Install into Maya:** drag `install.mel` into the Maya viewport (or `source` it). It works out its own location through the `ScriptLocator` dummy proc + `whatIs`, then adds a shelf button to the current shelf for each `AddPluginToShelf("<scriptName>", "<label>")` call at the bottom of the file.
- **What a shelf button does:** it appends `<repo>/src/` to `sys.path`, then runs `exec(open("<repo>/src/mayaRiggingTools/tools/<scriptName>.py").read())`. A tool script is therefore run as a top-level script, not imported. It must finish by building and showing its own UI (e.g. `LimbRiggerWidget().show()` at module bottom).
- **Shelf icons:** `assets/icons/<scriptName>.png` is used if it exists; otherwise Maya's default `pythonFamily.png`.
- **Adding a new tool:** create `src/mayaRiggingTools/tools/<name>.py`, optionally add `assets/icons/<name>.png`, and add an `AddPluginToShelf("<name>", "<Label>");` line to `install.mel`.

## Editor setup (outside Maya)

`vendor/mayaSDK/` contains **stub/type-hint copies** of `maya`, `pymel`, `PySide6`, `shiboken6` and `flux`, used for IDE autocompletion only. Maya provides the real modules at runtime. Do not edit them, and do not try to run tools against them. `.env` sets `PYTHONPATH=./src;./vendor/mayaSDK` and `.vscode/settings.json` enables `python.terminal.useEnvFile` so the editor resolves those imports.

## Architecture

- `src/mayaRiggingTools/Core/mayaUtilites.py` (filename spelled this way; keep it): stateless helpers that wrap `maya.cmds` for building rigs. These include parent lookup, FK circle controllers (`ac_<jnt>` + `_grp`), IK box controllers (`ac_ik_<jnt>` + `_grp`), curve shapes built through `mel.eval("curve ...")`, and world-space position helpers that use `maya.OpenMaya.MVector`.
- `src/mayaRiggingTools/Core/mayaWidget.py`: `QMayaWidget`, the base class for every tool window. It parents itself to Maya's main window (`MQtUtil.mainWindow()` wrapped through `shiboken6.wrapInstance`) and makes itself a separate window. It stays a singleton by setting its `objectName` to `GetWidgetHash()` and deleting any existing child of the Maya main window that has the same name. Subclasses that need their own singleton slot must override `GetWidgetHash` with that exact name and casing.
- `src/mayaRiggingTools/tools/*.py`: one file per tool. The pattern (see `limbRigger.py`) is:
  - a logic class that holds rig state and raises a tool-specific exception for user errors;
  - a `QMayaWidget` subclass that drives it and turns those exceptions into `QMessageBox.critical`;
  - an `importlib.reload(...)` of Core modules at the top, so edits to Core take effect when the shelf button is clicked again without restarting Maya. Keep this reload when adding Core dependencies you are iterating on.

## Rig naming conventions (used by the limb rigger)

- FK controller: `ac_<joint>`, group `ac_<joint>_grp`
- IK end controller: `ac_ik_<joint>`; pole-vector locator: `ac_ik_<midJoint>`
- IK handle: `ikHandle_<nameBase>`
- IK/FK blend controller: `<nameBase>_ikfk_blend`, with a 0–1 `ikfk_blend` attribute that drives visibility, `ikBlend` and orient-constraint weights through `mc.expression`
- Top group: `<nameBase>_rig_grp`
