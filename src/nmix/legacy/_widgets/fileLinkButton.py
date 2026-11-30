import nuke
from Qt import QtCompat
from Qt import QtCore
from Qt import QtGui
from Qt import QtWidgets
from mpc.nuke.compTools.comp.lightMix import (
	utils as _lightMixUtils,
	_settings,
)


_FILE_LINK_KNOB_SIZE = (16, 16)
_FILE_LINK_ICON_SCALE = .48
_FILE_LINK_KNOB_MARGINS = (25, 0, 0, 0)

_FILE_LINK_KNOB_STYLESHEET = """
	QWidget {{
		border: 1px solid black;
		margin-left: {0}px;
		margin-right: {1}px;
		background-color: {2};
	}}
	QWidget[fileIcon="true"] {{
		background-color: {3};
	}}
	QWidget[localIcon="true"] {{
		background-color: {4};
	}}
	QWidget:focus {{ outline: none; }}
	""".format(
	_FILE_LINK_KNOB_MARGINS[0],
	_FILE_LINK_KNOB_MARGINS[2],
	_settings.LIGHTMIX_FILE_LINK_COLORS.get("default"),
	_settings.LIGHTMIX_FILE_LINK_COLORS.get("file"),
	_settings.LIGHTMIX_FILE_LINK_COLORS.get("local"),
)



class LightMixFileLinkPushButton(QtWidgets.QPushButton):
	""" QPushButton subclass that allows us to switch between local and _file knob values """
	def __init__(self, parent=None):
		""" Constructor

			Args:
				parent (QWidget): knob object for which we are the UI
		"""
		super(self.__class__, self).__init__(parent)
		# only focus via clicks, no tabs
		self.setFocusPolicy(QtCore.Qt.ClickFocus)
		self.setToolTip(_settings.FILE_LINK_TOOLTIP)
		self._knob = nuke.thisKnob()
		self._node = nuke.thisNode()
		self._fileKnobName = self._knob.name().replace("_link", "")
		self._linkKnobName = self._knob.name().replace("_file_link", "")
		self.setStyleSheet(_FILE_LINK_KNOB_STYLESHEET)
		self.setIcon(QtGui.QIcon(QtGui.QPixmap(":/lightMix/knobIcons/defaultIcon")))
		self.setIconSize(QtCore.QSize(_FILE_LINK_KNOB_SIZE[0] * _FILE_LINK_ICON_SCALE, _FILE_LINK_KNOB_SIZE[0] * _FILE_LINK_ICON_SCALE))
		self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
		self.customContextMenuRequested.connect(self._contextMenu)
		self.pressed.connect(self._contextMenu)


	def _contextMenu(self, point=None):
		point = point or self.mapFromGlobal(QtGui.QCursor.pos())
		linkedKnob = self.node()[self._linkKnobName]
		fileKnob = self.node()[self._fileKnobName]
		menu = QtWidgets.QMenu("options")
		if self.lightMixAssetURI() and not _lightMixUtils.knobIsDefault(fileKnob) and not _lightMixUtils.knobComp(fileKnob, linkedKnob):
			fileAction = menu.addAction("Set to file")
			fileAction.triggered.connect(self._fileAction)
		if not _lightMixUtils.knobIsDefault(linkedKnob):
			defaultAction = menu.addAction("Set to default")
			defaultAction.triggered.connect(self._defaultAction)
		menu.exec_(self.mapToGlobal(point))


	def setToFile(self):
		""" Sets our linkedKnob value to be equal to our fileKnob value """
		_lightMixUtils.copyKnobValues(self.fileKnob(), self.linkedKnob())


	def setToDefault(self):
		""" Sets our linkedKnob value to its defaultValue """
		_lightMixUtils.setToDefault(self.linkedKnob())


	def _fileAction(self):
		""" Handles user clicks on "Set to file" menu item """
		nuke.Undo.new()
		nuke.Undo.name("set {0} {1} to file".format(self.node().name(), self._linkKnobName))
		self.setToFile()


	def _defaultAction(self):
		""" Handles user clicks on "Set to default" menu item """
		nuke.Undo.new()
		nuke.Undo.name("set {0} {1} to default".format(self.node().name(), self._linkKnobName))
		self.setToDefault()


	def sizeHint(self):
		""" Overridden base method to ensure file_link knob is drawn to correct size """
		return QtCore.QSize(_FILE_LINK_KNOB_SIZE[0] + _FILE_LINK_KNOB_MARGINS[0] + _FILE_LINK_KNOB_MARGINS[2], _FILE_LINK_KNOB_SIZE[1])


	def event(self, e):
		""" Catches QtCore.QEvent.Show events (just after widget is shown) to refresh oneself """
		if e.type() == QtCore.QEvent.Show:
			self.refresh()
		return super(self.__class__, self).event(e)


	def lightMixAssetURI(self):
		return _lightMixUtils.getAssetURI(self.node())


	def knob(self):
		return self._knob


	def node(self):
		return self._knob.node()


	def fileKnob(self):
		if self.node().knobs().get(self._fileKnobName):
			return self.node()[self._fileKnobName]
		return None


	def linkedKnob(self):
		if self.node().knobs().get(self._linkKnobName):
			return self.node()[self._linkKnobName]
		return None


	def state(self):
		stateName = "default"
		linkedKnob = self.node()[self._linkKnobName]
		fileKnob = self.node()[self._fileKnobName]
		if linkedKnob and fileKnob:
			if linkedKnob.hasExpression() and _lightMixUtils.knobIsDefault(linkedKnob):
				return stateName
			#set YELLOW if our local linkedKnob is not identical to our fileKnob
			elif not _lightMixUtils.knobComp(fileKnob, linkedKnob):
				stateName = "local"
			#linkedKnob is equal to fileKnob, highlight as GREEN if fileKnob is not default (or is animated)
			elif not _lightMixUtils.knobIsDefault(fileKnob):
				stateName = "file"
		return stateName


	def refreshIcon(self):
		""" Determines which icon should be displayed, based on knob's current value """
		properties = {
			"fileIcon": False,
			"localIcon": False,
		}
		linkedKnob = self.node()[self._linkKnobName]
		fileKnob = self.node()[self._fileKnobName]
		iconName = "defaultIcon"
		if linkedKnob and fileKnob:
			if linkedKnob.hasExpression() and _lightMixUtils.knobIsDefault(linkedKnob):
				pass
			#set YELLOW if our local linkedKnob is not identical to our fileKnob
			elif not _lightMixUtils.knobComp(fileKnob, linkedKnob):
				iconName = "localIcon"
				properties["localIcon"] = True
			#linkedKnob is equal to fileKnob, highlight as GREEN if fileKnob is not default (or is animated)
			elif not _lightMixUtils.knobIsDefault(fileKnob):
				iconName = "fileIcon"
				properties["fileIcon"] = True

		fullIconName = ":/lightMix/knobIcons/{}".format(iconName)
		buttonIcon = QtGui.QIcon(QtGui.QPixmap(fullIconName))
		self.setIcon(buttonIcon)
		for propertyName in properties:
			self.setProperty(propertyName, QtCompat.toVariant(properties[propertyName]))
		self.style().unpolish(self)
		self.style().polish(self)


	def _updateParentWidget(self):
		# update styleSheets of our parent/grandparent widget to ensure formatting is correct
		if self.parentWidget():
			parent = self.parentWidget()
			# size constrain our parent layout to ensure we are drawn properly
			parent.layout().setSizeConstraint(QtWidgets.QLayout.SetFixedSize)
			# set stylesheet of grandparent (ONLY if unset) to ensure that disable_cc/mute/solo knobs are indented properly
			grandparent = parent.parentWidget()
			if grandparent and not grandparent.styleSheet():
				grandparent.setStyleSheet("QCheckBox[text='disable cc'] {margin-left: 130px; margin-right: 6px;}")
			# set alignment of linkedKnob label
			nextWidget = self.nextInFocusChain()
			for child in nextWidget.children():
				if isinstance(child, QtWidgets.QLabel):
					child.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
					child.setStyleSheet("QLabel {min-width: 84px;}")
					if child.text() in ["exposure", "saturation", "diffuse", "specular"]:
						child.setStyleSheet("QLabel {min-width: 88px; margin-right: 1px;}")


	def refresh(self):
		""" Refreshes FileLink widget UI """
		try:
			self._updateParentWidget()
			# refresh the icon/bgColor of our widget
			self.refreshIcon()
		# ignore case that GUI objects have been deleted as we try to refresh them
		except RuntimeError:
			pass


	def makeUI(self):
		return self


	def updateValue(self):
		""" Required by Nuke """
		pass
