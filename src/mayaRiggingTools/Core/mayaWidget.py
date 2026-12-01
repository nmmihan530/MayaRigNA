import maya.cmds as mc
from PySide6.QtWidgets import QMainWindow, QWidget
from PySide6.QtCore import Qt

import maya.OpenMayaUI as omui
from shiboken6 import wrapInstance

def GetMayaMainWindow()->QMainWindow:
    mayaMainWindow = omui.MQtUtil.mainWindow()
    # mayaMainWindow is a low C++ object, we convert it to an int to get its address, and then convert to python QMainWindow
    return wrapInstance(int(mayaMainWindow), QMainWindow)

def RemoveWidgetWithHash(hashName):
    for widget in GetMayaMainWindow().findChildren(QWidget, hashName):
        widget.deleteLater()


# creates a class called QMayaWidget that is based on QWidget
class QMayaWidget(QWidget):
    def __init__(self):
        super().__init__(parent = GetMayaMainWindow())

        # remove any existing widget the has the has name 
        RemoveWidgetWithHash(self.GetWidgetHash())

        # give every new instance of this widget the same widget hash as their name
        self.setObjectName(self.GetWidgetHash())
        self.setWindowFlags(Qt.WindowType.Window)

    # a hash a globally unique id 
    def GetWidgetHash(self):
        return "3c82130c25835d8766507eb64bcf0903660a53ace19042252f5d4f80f3e97b42"


