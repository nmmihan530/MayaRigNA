import os
import re

from mayaRiggingTools.Core.mayaWidget import QMayaWidget
from PySide6.QtWidgets import (QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QFileDialog, QCheckBox, QListWidget, QMessageBox)

import maya.cmds as mc

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".exr", ".tga", ".tx")

# map type -> words a texture file name can end with to be recognized as that map
# e.g. "Body_BaseColor.png" -> material "Body", map "baseColor"
MAP_KEYWORDS = {
    "baseColor": ["basecolor", "base_color", "albedo", "diffuse", "color", "col"],
    "roughness": ["roughness", "rough"],
    "metalness": ["metallic", "metalness", "metal"],
    "normal":    ["normal", "normalgl", "normal_opengl", "nrm"],
    "height":    ["height", "displacement", "disp"],
    "emission":  ["emissive", "emission"],
    "opacity":   ["opacity", "alpha"],
}

# the longest keywords are checked first, so "basecolor" wins over "color"
KEYWORD_LIST = sorted(((keyword, mapType) for mapType, keywords in MAP_KEYWORDS.items() for keyword in keywords),
                      key=lambda pair: len(pair[0]), reverse=True)

SEPARATORS = "_-. "

# Arnold's disp_padding (Bounds Padding) set on every mesh that gets a material with a height map
DISPLACEMENT_PADDING = 0.499992132

# matches a UDIM tile number at the end of the name, e.g. "Body_BaseColor.1001"
UDIM_PATTERN = re.compile(r"[._](1\d{3})$")

# the attributes Maya connects from a place2dTexture to a file node when you make one in the Hypershade
PLACE2D_ATTRS = ["coverage", "translateFrame", "rotateFrame", "mirrorU", "mirrorV", "stagger",
                 "wrapU", "wrapV", "repeatUV", "offset", "rotateUV", "noiseUV",
                 "vertexUvOne", "vertexUvTwo", "vertexUvThree", "vertexCameraOne"]


def MatchMapType(stem):
    lowerStem = stem.lower()
    for keyword, mapType in KEYWORD_LIST:
        for separator in SEPARATORS:
            if lowerStem.endswith(separator + keyword):
                return stem[:-(len(keyword) + 1)], mapType

    return None, None


def MakeValidNodeName(name):
    # maya node names can only have letters, numbers and _, and can't start with a number
    name = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if not name or name[0].isdigit():
        name = "m_" + name
    return name


class TextureAssignerException(Exception):
    pass


class TextureAssigner:
    def __init__(self):
        # { "Body": { "baseColor": ("C:/textures/Body_BaseColor.png", False), ... }, ... }
        self.textureSets = {}
        self.unrecognizedFiles = []

    def ScanFolder(self, folder):
        if not os.path.isdir(folder):
            raise TextureAssignerException(f"{folder} is not a folder")

        self.textureSets = {}
        self.unrecognizedFiles = []

        # sorted so UDIM tile 1001 comes before 1002, 1003 ...
        for fileName in sorted(os.listdir(folder)):
            stem, extension = os.path.splitext(fileName)
            if extension.lower() not in IMAGE_EXTENSIONS:
                continue

            isUdim = False
            udimMatch = UDIM_PATTERN.search(stem)
            if udimMatch:
                isUdim = True
                stem = stem[:udimMatch.start()]

            material, mapType = MatchMapType(stem)
            if not mapType:
                self.unrecognizedFiles.append(fileName)
                continue

            material = MakeValidNodeName(material)
            maps = self.textureSets.setdefault(material, {})
            if mapType not in maps:  # for UDIMs, keep only the first tile; maya finds the rest
                path = os.path.join(folder, fileName).replace("\\", "/")
                maps[mapType] = (path, isUdim)

        if not self.textureSets:
            raise TextureAssignerException(f"No textures with a recognized name were found in {folder}")

    def BuildMaterials(self, assignToSelection):
        if not self.textureSets:
            raise TextureAssignerException("No textures loaded, please browse to a texture folder first")

        # grab the selection first, because creating nodes changes it
        selection = mc.ls(sl=True, type="transform") or []

        # use Arnold's shader when Arnold is loaded, otherwise Maya's built in standardSurface
        shaderType = "aiStandardSurface" if mc.pluginInfo("mtoa", q=True, loaded=True) else "standardSurface"

        createdShadingGroups = {}
        # one undo chunk, so a single ctrl+z removes everything this tool made
        mc.undoInfo(openChunk=True)
        try:
            for material, maps in self.textureSets.items():
                createdShadingGroups[material] = self.BuildMaterial(material, maps, shaderType)

            if assignToSelection and selection:
                self.AssignToObjects(createdShadingGroups, selection)
        finally:
            mc.undoInfo(closeChunk=True)

        if selection:
            mc.select(selection, r=True)
        else:
            mc.select(cl=True)

        return list(createdShadingGroups.values())

    def BuildMaterial(self, material, maps, shaderType):
        shader = mc.shadingNode(shaderType, asShader=True, n=f"{material}_mtl")
        shadingGroup = mc.sets(renderable=True, noSurfaceShader=True, empty=True, n=f"{material}_SG")
        mc.connectAttr(f"{shader}.outColor", f"{shadingGroup}.surfaceShader", f=True)

        for mapType, (path, isUdim) in maps.items():
            isColorData = mapType in ("baseColor", "emission")
            fileNode = self.CreateFileNode(f"{material}_{mapType}_file", path, isUdim, isColorData)

            if mapType == "baseColor":
                mc.connectAttr(f"{fileNode}.outColor", f"{shader}.baseColor", f=True)

            elif mapType == "roughness":
                mc.connectAttr(f"{fileNode}.outAlpha", f"{shader}.specularRoughness", f=True)

            elif mapType == "metalness":
                mc.connectAttr(f"{fileNode}.outAlpha", f"{shader}.metalness", f=True)

            elif mapType == "emission":
                mc.connectAttr(f"{fileNode}.outColor", f"{shader}.emissionColor", f=True)
                mc.setAttr(f"{shader}.emission", 1)

            elif mapType == "opacity":
                mc.connectAttr(f"{fileNode}.outColor", f"{shader}.opacity", f=True)

            elif mapType == "normal":
                # a bump2d node set to "Tangent Space Normals" reads a normal map
                bumpNode = mc.shadingNode("bump2d", asUtility=True, n=f"{material}_normal_bump2d")
                mc.setAttr(f"{bumpNode}.bumpInterp", 1)
                mc.connectAttr(f"{fileNode}.outAlpha", f"{bumpNode}.bumpValue", f=True)
                mc.connectAttr(f"{bumpNode}.outNormal", f"{shader}.normalCamera", f=True)

            elif mapType == "height":
                # displacement goes into the shading group, not the shader
                displacementNode = mc.shadingNode("displacementShader", asShader=True, n=f"{material}_displacement")
                mc.connectAttr(f"{fileNode}.outAlpha", f"{displacementNode}.displacement", f=True)
                mc.connectAttr(f"{displacementNode}.displacement", f"{shadingGroup}.displacementShader", f=True)

        return shadingGroup

    def CreateFileNode(self, name, path, isUdim, isColorData):
        fileNode = mc.shadingNode("file", asTexture=True, isColorManaged=True, n=name)
        place2d = mc.shadingNode("place2dTexture", asUtility=True, n=f"{name}_place2d")

        for attr in PLACE2D_ATTRS:
            mc.connectAttr(f"{place2d}.{attr}", f"{fileNode}.{attr}", f=True)
        mc.connectAttr(f"{place2d}.outUV", f"{fileNode}.uvCoord", f=True)
        mc.connectAttr(f"{place2d}.outUvFilterSize", f"{fileNode}.uvFilterSize", f=True)

        mc.setAttr(f"{fileNode}.fileTextureName", path, type="string")

        if isUdim:
            mc.setAttr(f"{fileNode}.uvTilingMode", 3)  # 3 = UDIM (Mari)

        if not isColorData:
            # roughness, metalness, normal, height are data, not colors: they must be read as Raw
            mc.setAttr(f"{fileNode}.ignoreColorSpaceFileRules", 1)
            mc.setAttr(f"{fileNode}.colorSpace", "Raw", type="string")
            mc.setAttr(f"{fileNode}.alphaIsLuminance", 1)

        return fileNode

    def AssignToObjects(self, createdShadingGroups, objects):
        # one texture set: everything selected gets it
        if len(createdShadingGroups) == 1:
            material, shadingGroup = list(createdShadingGroups.items())[0]
            for obj in objects:
                self.AssignMaterial(obj, material, shadingGroup)
            return

        # several texture sets: each object gets the material whose name is in the object's name
        for obj in objects:
            for material, shadingGroup in createdShadingGroups.items():
                if material.lower() in obj.lower():
                    self.AssignMaterial(obj, material, shadingGroup)
                    break

    def AssignMaterial(self, obj, material, shadingGroup):
        mc.sets(obj, e=True, forceElement=shadingGroup)

        # Arnold's displacement padding lives on the mesh, so set it once we know which mesh got the material
        if "height" in self.textureSets[material]:
            self.SetDisplacementPadding(obj)

    def SetDisplacementPadding(self, obj):
        for shape in mc.listRelatives(obj, shapes=True, type="mesh", fullPath=True) or []:
            # aiDispPadding (Arnold > Displacement Attributes > Bounds Padding) only exists when Arnold is loaded
            if mc.attributeQuery("aiDispPadding", node=shape, exists=True):
                mc.setAttr(f"{shape}.aiDispPadding", DISPLACEMENT_PADDING)


class TextureAssignerWidget(QMayaWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Texture Assigner")

        self.assigner = TextureAssigner()

        masterLayout = QVBoxLayout()
        self.setLayout(masterLayout)

        masterLayout.addWidget(QLabel("Pick the folder your textures were exported to"))

        folderLayout = QHBoxLayout()
        masterLayout.addLayout(folderLayout)
        folderLayout.addWidget(QLabel("folder:"))
        self.folderLineEdit = QLineEdit()
        self.folderLineEdit.setReadOnly(True)
        folderLayout.addWidget(self.folderLineEdit)
        browseBtn = QPushButton("Browse...")
        browseBtn.clicked.connect(self.BrowseBtnClicked)
        folderLayout.addWidget(browseBtn)

        masterLayout.addWidget(QLabel("found textures:"))
        self.foundList = QListWidget()
        masterLayout.addWidget(self.foundList)

        self.assignCheckBox = QCheckBox("Assign to selected objects")
        self.assignCheckBox.setChecked(True)
        masterLayout.addWidget(self.assignCheckBox)

        buildBtn = QPushButton("Create Materials")
        buildBtn.clicked.connect(self.BuildBtnClicked)
        masterLayout.addWidget(buildBtn)

    def BrowseBtnClicked(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Texture Folder")
        if not folder:
            return

        self.folderLineEdit.setText(folder)
        self.foundList.clear()
        try:
            self.assigner.ScanFolder(folder)
        except TextureAssignerException as e:
            QMessageBox.critical(self, "Failed to find textures", f"{e}")
            return

        for material, maps in self.assigner.textureSets.items():
            self.foundList.addItem(f"{material}: {', '.join(maps)}")
        for fileName in self.assigner.unrecognizedFiles:
            self.foundList.addItem(f"(skipped) {fileName}")

    def BuildBtnClicked(self):
        try:
            shadingGroups = self.assigner.BuildMaterials(self.assignCheckBox.isChecked())
            QMessageBox.information(self, "Materials created", f"Created: {', '.join(shadingGroups)}")
        except TextureAssignerException as e:
            QMessageBox.critical(self, "Failed to create materials", f"{e}")

    def GetWidgetHash(self):
        return "9f1c2e7a4b6d8053e1f2a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8"


TextureAssignerWidget().show()
