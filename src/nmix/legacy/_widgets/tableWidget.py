from builtins import str
from builtins import range
import nuke
from Qt import QtCompat
from Qt import QtCore
from Qt import QtGui
from Qt import QtWidgets
from mpc.nuke.compTools.comp.lightMix import (
	_settings,
	utils as _lightMixUtils
)
from mpc.nuke.compTools.comp.lightMix._widgets import (
	tablePushButton as _lightMixTablePushButton,
	utilityViews as _utilityViews,
)
from mpc.nuke.compTools import utils as _ctUtils



class LightMixTableWidget(QtWidgets.QTableWidget):
	""" QTableWidget subclass that represents our edit/solo/mute/etc. table
	"""
	def __init__(self, parent=None, name=None, knob=None, node=None):
		""" Constructor

			Keyword Args:
				parent (QWidget): our parent widget
				name (string): name of our parent tab (i.e. "multiLights", "diffuse", etc.)
				index (int): our index within our parent QTabWidget
		"""
		super(LightMixTableWidget, self).__init__(parent)
		self._knob = knob
		self._node = node
		self._name = name
		self._nodeType = "lightMult" if self.node and _lightMixUtils.isLightMult(self.node) else "lightMix"
		self._numNodeLights = _lightMixUtils.numNodeLights(self.node) if self.node else 0
		self._nodeKnobs = self.node.knobs() if self.node else {}
		self.setShowGrid(True)

		if QtCompat.__binding__ in ("PySide2", "PyQt5"):
			self.verticalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Fixed)
			self.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Fixed)
			self.verticalHeader().setSectionsClickable(True)
		else:
			self.verticalHeader().setResizeMode(QtWidgets.QHeaderView.Fixed)
			self.horizontalHeader().setResizeMode(QtWidgets.QHeaderView.Fixed)
			self.verticalHeader().setClickable(True)

		rowHeight = 24
		self.verticalHeader().setDefaultSectionSize(rowHeight)
		self.verticalHeader().setMinimumSectionSize(rowHeight)
		self.verticalHeader().setMaximumSectionSize(rowHeight)

		self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
		self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
		# hide horizontal header
		self.horizontalHeader().setVisible(False)
		self.verticalHeader().sectionClicked.connect(self._verticalHeaderSectionClicked)
		# grab table colors from current nuke preferences
		colors = {
			"background-color": _ctUtils.intToRgb(nuke.toNode("preferences")["UIBaseColor"].value()),
			"alternate-background-color": _ctUtils.intToRgb(nuke.toNode("preferences")["UIBackColor"].value()),
		}
		self.setStyleSheet("""
			QTableWidget {{
				border: 0px;
				background-color: #{alternate-background-color};
				margin: 0px;
				padding: 0px;
			}}
			QTableWidget QHeaderView::section {{
				padding: 4;
				background-color: #{alternate-background-color};
				border-bottom: 1px solid #222222;
				border-left: 0px;
				border-right: 1px solid #222222;
				border-top: 0px;
			}}
			QTableCornerButton::section {{
				border-top: 0px;
				border-left: 0px;
				padding: 4;
				border-bottom: 1px solid #222222;
				border-right: 1px solid #222222;
				background: #{alternate-background-color};
			}}""".format(**colors)
		)
		self.verticalHeader().setDefaultAlignment(QtCore.Qt.AlignVCenter | QtCore.Qt.AlignRight)
		self.setItemDelegate(_utilityViews.NoFocusDrawnDelegate())
		self.setFocusPolicy(QtCore.Qt.NoFocus)
		self.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
		self.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectColumns)
		self._knobToggle = {"mute": False, "graded": False, "edit": False, "solo": False}
		# force right-clicks in vertical header to NOT reveal "Manage user knobs" window
		self.verticalHeader().setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
		self.refresh()

	@property
	def knob(self):
		return self._knob

	@property
	def node(self):
		return self._node

	@property
	def name(self):
		return self._name

	@property
	def cols(self):
		columns = []
		if not self.node or not self.name:
			return columns
		knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(self.name)
		if not knobPrefix:
			return _settings.LIGHTMIX_SHADING_LAYERS
		for lightNum in range(self.numNodeLights):
			columns.append(str(lightNum))
		return columns

	@property
	def rows(self):
		if self.nodeType == "lightMult":
			return ("edit", "solo", "mute", "graded")
		return ("edit", "solo", "mute", "graded", "comped")

	@property
	def nodeType(self):
		return self._nodeType

	@property
	def numNodeLights(self):
		return _lightMixUtils.numNodeLights(self.node) if self.node else 0

	@property
	def nodeKnobs(self):
		return self._nodeKnobs


	def buildTable(self):
		""" Populates table for our current set of rows/columns
		"""
		if not len(self.rows) or not len(self.cols):
			return
		self.clear()
		self.setRowCount(len(self.rows))
		self.setColumnCount(len(self.cols))
		# populate table with buttons
		for i, row in enumerate(self.rows):
			self.setVerticalHeaderItem(i, QtWidgets.QTableWidgetItem(str(row)))
			for j, col in enumerate(self.cols):
				if i == 0:
					buttonText = str(j)
					if self.name == "shading" and j < len(_settings.LIGHTMIX_SHADING_LAYERS):
						buttonText = _settings.LIGHTMIX_SHADING_LAYERS[j]
				else:
					buttonText = row.lower()[0]
				button = _lightMixTablePushButton.LightMixTablePushButton(parent=self, text=buttonText, row=i, col=j, node=self.node)
				button.cellWidgetClicked.connect(self._cellWidgetClicked)
				button.jumpIn.connect(self._jumpIn)
				button.toggleCollapse.connect(self._toggleCollapse)
				button.collapseAll.connect(self._collapseAll)
				button.expandAll.connect(self._expandAll)
				button.allToFile.connect(self._allToFile)
				button.allToDefault.connect(self.setKnobsAtColumnToDefault)
				self.setCellWidget(i, j, button)
				knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(self.name)
				componentName = "{0}{1}".format(knobPrefix, j)
				if self.name == "shading" and j < len(_settings.LIGHTMIX_SHADING_LAYERS):
					componentName = _settings.LIGHTMIX_SHADING_LAYERS[j]
				operationName = "{0} {1}".format(row, componentName)
				# determine tooltip for button in question
				operationHelp = "click to toggle visibility of {0}'s grading knobs".format(componentName)
				if row == "solo":
					operationHelp = "click to solo {0} (shuffle to RGB)".format(componentName)
				elif row == "mute":
					operationHelp = "click to mute {0} (multiply by zero)".format(componentName)
				elif row == "graded":
					operationName = "disable {0} grades".format(componentName)
					operationHelp = "click to toggle {0}'s top-level grades (gain, multiply, etc.)".format(componentName)
					if _lightMixUtils.isLightMult(self.node):
						operationHelp = "click to toggle {0}'s color/exposure changes".format(componentName)
				elif row == "comped":
					operationName = "disable {0} internals".format(componentName)
					operationHelp = "click to toggle {0}'s internal grades (disables everything internally along grading spine)".format(componentName)
				button.setToolTip("<font><b>{0}</b><br>{1}</font>".format(operationName, operationHelp))
		# set headers for shading tab so that columns will resize correctly
		if self.name == "shading":
			self.setHorizontalHeaderLabels(_settings.LIGHTMIX_SHADING_LAYERS)

		self.setFixedHeight(self.verticalHeader().length() + 8)
		self.resizeColumnsToContents()
		self.resizeRowsToContents()


	def _verticalHeaderSectionClicked(self, index):
		""" Handles a click on our vertical header - allows us to mute/disable/knobs all at once

			Args:
				index (int): the index of vertical header that was clicked
		"""
		rowName = str(self.verticalHeaderItem(index).text())
		if self._knobToggle.get(rowName) is not None:
			tabName = self.name
			knobSuffix = _settings.ROW_NAME_TO_KNOB_SUFFIX.get(rowName)
			if not knobSuffix:
				return
			nodeKnobs = self.nodeKnobs
			knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(tabName)
			# get list of knobs to toggle (all solos/mutes/disables, depending on row header clicked)
			knobsToToggle = []
			for j in range(self.columnCount()):
				lightNum = j
				if tabName == "shading":
					lightNum = ""
					knobPrefix = _settings.LIGHTMIX_SHADING_LAYERS[j]
				knobName = "{0}{1}_{2}".format(knobPrefix, lightNum, knobSuffix)
				if nodeKnobs.get(knobName):
					knobsToToggle.append(nodeKnobs.get(knobName))
			# adjust our knob_toggle dictionary for non-"solo" knobs
			if rowName != "solo":
				value = list(set([knob.value() for knob in knobsToToggle]))
				if len(value) == 1:
					self._knobToggle[rowName] = not value[0]
				knobValue = self._knobToggle[rowName]
			# otherwise, just set the knob to default (all "solo" knobs turned off by header click
			else:
				knobValue = False
			for knob in knobsToToggle:
				knob.setValue(knobValue)
				if "group" in knob.name():
					groupBeginKnob = nodeKnobs.get("{0}_group_begin".format(knob.name().split("_")[0]))
					if groupBeginKnob:
						groupBeginKnob.setVisible(knobValue)
			self._knobToggle[rowName] = not self._knobToggle[rowName]
			if "group" in knob.name():
				self.refresh()


	def getMuteNodeForKnobPrefix(self, knobPrefix):
		""" Gets the internal mute node (a Multiply node) for given knobPrefix

			Args:
				knobPrefix (string): prefix with which to search for matching label Mute node

			Returns:
				muteNode (node): Multiply node whose label matches the input knobPrefix
		"""
		muteNode = None
		if self.node.output():
			copyNodesInSpine = []
			spineNode = self.node.output()
			while spineNode:
				if spineNode.Class() == "Copy":
					copyNodesInSpine.append(spineNode)
				spineNode = spineNode.input(0)
			matchingCopyNodes = [node for node in copyNodesInSpine if knobPrefix == node["to0"].value().split('.')[0].split('_')[0]]
			copyNode = matchingCopyNodes[0] if len(matchingCopyNodes) else None
			if copyNode and copyNode.input(1) and copyNode.input(1).Class() == "Multiply":
				muteNode = copyNode.input(1)
		return muteNode


	def getSaturationNodeForKnobPrefix(self, knobPrefix):
		""" Gets the internal Grade node for given knobPrefix

			Args:
				knobPrefix (string): prefix with which to search for matching label Mute node

			Returns:
				gradeNode (node): Grade node whose label matches the input knobPrefix
		"""
		saturationNode = None
		knownLinkKnobName = "{0}_saturation".format(knobPrefix)
		knownKnob = self.nodeKnobs.get(knownLinkKnobName)
		if knownKnob and knownKnob.Class() == "Link_Knob" and knownKnob.getLink():
			saturationNodeName = knownKnob.getLink().split(".")[0]
			saturationNode = self.node.node(saturationNodeName)
		return saturationNode


	def getInternallyAddedNodes(self, knobPrefix):
		""" Gets the internal nodes added to adjust a given knobPrefix

			Args:
				knobPrefix (string): prefix with which to search for internally added adjustment nodes

			Returns:
				compedNodes (list): nodes added internally between the Grade/Saturation and Mute nodes, Grade/Saturation inclusive, Mute exclusive
		"""
		compedNodes = []
		if self.node:
			satNode = self.getSaturationNodeForKnobPrefix(knobPrefix)
			muteNode = self.getMuteNodeForKnobPrefix(knobPrefix)
			if satNode and muteNode:
				prevNode = muteNode.input(0)
				while prevNode and prevNode != satNode.input(0):
					if prevNode.Class() != "Dot":
						compedNodes.append(prevNode)
					prevNode = prevNode.input(0)
			if satNode and satNode.input(0):
				satNodeInput = satNode.input(0)
				if satNodeInput.Class() == "Grade" and satNodeInput["disable"].hasExpression() and satNodeInput["label"].value() == satNode["label"].value():
					compedNodes.append(satNodeInput)
		return compedNodes


	def _jumpIn(self):
		""" Handler for button emission of "jumpIn" signals - pulls up DAG for lightMix internals for current AOV
		"""
		tabName = self.name
		knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(tabName)
		if not knobPrefix:
			knobPrefix = _settings.LIGHTMIX_SHADING_LAYERS[self.sender().col]
		lightNum = "" if tabName == "shading" else self.sender().col
		compedNodes = self.getInternallyAddedNodes("{0}{1}".format(knobPrefix, lightNum))
		if len(compedNodes):
			nuke.showDag(self.node)
			with self.node:
				# store current selections, then deselect all and select only nodes in question
				selected = nuke.selectedNodes()
				for n in selected:
					n.setSelected(False)
				for n in compedNodes:
					n.setSelected(True)
				# zoom fit to nodes in question
				nuke.zoomToFitSelected()
				# restore selections
				for n in compedNodes:
					n.setSelected(False)
				for n in selected:
					n.setSelected(True)


	def _toggleCollapse(self):
		""" Toggle the collapse of our current knob group
		"""
		col = self.sender().col
		knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(self.name)
		if not knobPrefix:
			knobPrefix = _settings.LIGHTMIX_SHADING_LAYERS[col]
		lightNum = "" if self.name == "shading" else col
		knobName = "{0}{1}_group_begin".format(knobPrefix, lightNum)
		knob = self.nodeKnobs.get(knobName)
		if knob.value():
			knob.setValue(False)
		else:
			knob.setValue(True)


	def _collapseAll(self):
		""" Collapse all knob groups in current tab
		"""
		knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(self.name)
		if self.name == "shading":
			for colName in _settings.LIGHTMIX_SHADING_LAYERS:
				knobName = "{0}_group_begin".format(colName)
				knob = self.nodeKnobs.get(knobName)
				knob.setValue(False)
		else:
			for i in range(_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS):
				knobName = "{0}{1}_group_begin".format(knobPrefix, i)
				knob = self.nodeKnobs.get(knobName)
				knob.setValue(False)


	def _expandAll(self):
		""" Expand all knob groups in current tab
		"""
		knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(self.name)
		if self.name == "shading":
			for colName in _settings.LIGHTMIX_SHADING_LAYERS:
				knobName = "{0}_group_begin".format(colName)
				knob = self.nodeKnobs.get(knobName)
				knob.setValue(True)
		else:
			for i in range(_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS):
				knobName = "{0}{1}_group_begin".format(knobPrefix, i)
				knob = self.nodeKnobs.get(knobName)
				knob.setValue(True)


	def _getFileLinkObjects(self, column):
		""" Gets fileLink objects (as returned from PyCustom_Knob's "getObject()") for our current light number

			Args:
				column (int): column (lightNum/shadingAov) for which we need list of fileLink objects

			Returns:
				fileLinkObjects (list): "getObject()" returns for each corresponding file_link knob
		"""
		tabName = self.name
		knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(tabName)
		if not knobPrefix:
			knobPrefix = _settings.LIGHTMIX_SHADING_LAYERS[column]
		lightNum = "" if tabName == "shading" else column
		fileLinkObjects = []
		knobLabels = list(_settings.LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME.keys())
		knobLabels.extend(list(_settings.LIGHTMULT_LINKED_KNOB_LABEL_TO_NAME.keys()))
		nodeKnobs = self.node.knobs()
		for linkedKnobName in knobLabels:
			knobName = "{0}{1}_{2}_file_link".format(knobPrefix, lightNum, linkedKnobName)
			if nodeKnobs.get(knobName) and nodeKnobs.get(knobName).getObject():
				fileLinkObjects.append(nodeKnobs.get(knobName).getObject())
		return fileLinkObjects


	def _allToFile(self, column=None):
		""" Handler for button emissions of "allToFile" signals - sets all corresponding knobs to File value
		"""
		if column is None:
			column = self.sender().col
		fileLinkObjects = self._getFileLinkObjects(column)
		if len(fileLinkObjects):
			tabName = self.name
			knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(tabName)
			lightNum = column
			if not knobPrefix:
				knobPrefix = _settings.LIGHTMIX_SHADING_LAYERS[column]
				lightNum = ""
			knobPrefix = "{0}{1}".format(knobPrefix, lightNum)
			nuke.Undo.begin()
			nuke.Undo.name("set {0} {1} values to default".format(self.node.name(), knobPrefix))
			for fileLinkObject in fileLinkObjects:
				fileLinkObject.setToFile()
			nuke.Undo.end()
		self.refresh()


	def setKnobsAtColumnToDefault(self, column=None):
		""" Handler for button emissions of "allToFile" signals - sets all corresponding knobs to default value
		"""
		if column is None:
			column = self.sender().col
		fileLinkObjects = self._getFileLinkObjects(column)
		if len(fileLinkObjects):
			tabName = self.name
			knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(tabName)
			lightNum = column
			if not knobPrefix:
				knobPrefix = _settings.LIGHTMIX_SHADING_LAYERS[column]
				lightNum = ""
			knobPrefix = "{0}{1}".format(knobPrefix, lightNum)
			nuke.Undo.begin()
			nuke.Undo.name("set {0} {1} values to default".format(self.node.name(), knobPrefix))
			for fileLinkObject in fileLinkObjects:
				fileLinkObject.setToDefault()
			nuke.Undo.end()
		self.refresh()


	def _cellWidgetClicked(self):
		""" Handles click in cell of our tableWidget
		"""
		tabName = self.name
		column = self.sender().col
		lightNum = column
		rowName = str(self.verticalHeaderItem(self.sender().row).text())
		knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(tabName)
		if tabName == "shading":
			lightNum = ""
			knobPrefix = _settings.LIGHTMIX_SHADING_LAYERS[column]
		knobSuffix = _settings.ROW_NAME_TO_KNOB_SUFFIX.get(rowName)
		if not knobSuffix:
			return
		if knobSuffix == "comped":
			compedNodes = self.getInternallyAddedNodes("{0}{1}".format(knobPrefix, lightNum))
			if len(compedNodes) > 2:
				compedNodes = compedNodes[:-2]
				compedNodesDisableKnobs = [node["disable"] for node in compedNodes if "disable" in node.knobs()]
				if len(compedNodesDisableKnobs):
					compedNodesActivatedDisableKnobs = [knob for knob in compedNodesDisableKnobs if knob.value()]
					disableValue = len(compedNodesActivatedDisableKnobs) < len(compedNodesDisableKnobs)
					for knob in compedNodesDisableKnobs:
						knob.setValue(disableValue)
					self.refresh()
			return
		knobName = "{0}{1}_{2}".format(knobPrefix, lightNum, knobSuffix)
		# set knob accordingly, if it exists
		nodeKnobs = self.node.knobs()
		if knobName in nodeKnobs:
			nodeKnobs.get(knobName).setValue(self.sender().value)
			if "group" in knobName:
				groupBeginKnob = nodeKnobs.get("{0}_group_begin".format(knobName.split("_")[0]))
				if groupBeginKnob:
					groupBeginKnob.setVisible(self.sender().value)


	def refresh(self):
		""" Refreshes the UI of our table, updating disable/mute/solo/etc. entries to reflect current node state
		"""
		rows = self.rows
		tabName = self.name
		knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX.get(tabName)
		# rebuild the table if our number of columns (number of lights) has changed
		if self.columnCount() != len(self.cols):
			self.buildTable()
		# flip thru columns/rows, setting our table contents to match nodes knob values
		for col, columnName in enumerate(self.cols):
			lightNum = col
			if tabName == "shading":
				lightNum = ""
				knobPrefix = _settings.LIGHTMIX_SHADING_LAYERS[col]
			for row, rowName in enumerate(rows):
				knobSuffix = _settings.ROW_NAME_TO_KNOB_SUFFIX.get(rowName)
				if not knobSuffix:
					continue
				knobName = "{0}{1}_{2}".format(knobPrefix, lightNum, knobSuffix)
				# make sure we have the named knob...
				if knobName in self.nodeKnobs:
					# set the cell value to mirror the knob value
					self.cellWidget(row, col).value = self.nodeKnobs.get(knobName).value()
			# update "graded" row for this column
			if self.nodeType.startswith("lightMix"):
				gradedPushbutton = self.cellWidget(len(rows) - 2, col)
				suffixes = list(_settings.LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME.keys())
			else:
				gradedPushbutton = self.cellWidget(len(rows) - 1, col)
				suffixes = list(_settings.LIGHTMULT_LINKED_KNOB_LABEL_TO_NAME.keys())
			if gradedPushbutton:
				file, local = False, False
				for suffix in suffixes:
					fileLinkKnobName = "{0}{1}_{2}_file_link".format(knobPrefix, lightNum, suffix)
					fileLinkKnob = self.nodeKnobs.get(fileLinkKnobName)
					if fileLinkKnob:
						widget = fileLinkKnob.getObject()
						if not widget:
							continue
						widgetState = widget.state()
						if widgetState == "local":
							local = True
							file = False
							break
						elif widgetState == "file":
							file = True
				if file:
					gradedPushbutton.setGreen()
				elif local:
					gradedPushbutton.setYellowOrange()
				else:
					gradedPushbutton.setClear()
			# update "comped" row for this column (only for lightMix nodes)
			if self.nodeType.startswith("lightMix"):
				compedPushbutton = self.cellWidget(len(rows) - 1, col)
				if compedPushbutton:
					compedNodes = self.getInternallyAddedNodes("{0}{1}".format(knobPrefix, lightNum))
					if len(compedNodes) > 2:
						compedPushbutton.setPurple()
						compedNodes = compedNodes[:-2]
						compedNodesDisableKnobs = [cNode["disable"] for cNode in compedNodes if "disable" in cNode.knobs()]
						compedNodesActivatedDisableKnobs = [knob for knob in compedNodesDisableKnobs if knob.value()]
						allCompedNodesDisabled = len(compedNodesDisableKnobs) == len(compedNodesActivatedDisableKnobs)
						compedPushbutton.value = allCompedNodesDisabled
					else:
						compedPushbutton.setFullClear()
