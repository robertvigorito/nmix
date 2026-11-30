from builtins import str
from builtins import range
import functools
import nuke
from Qt import QtGui
from Qt import QtCore
from Qt import QtWidgets
from mpc.pyqtUtils import utils as _pyqtUtils
from mpc.nuke.compTools.comp.lightMix import (
	build as _lightMixBuild,
	utils as _lightMixUtils,
	callbacks as _lightMixCallbacks,
	_settings,
)
from mpc.nuke.compTools.comp.lightMix._widgets import (
	advancedWidget as _advancedTabWidget,
	tableWidget as _lightMixTableWidget,
)
import mpc.logging
_log = mpc.logging.getLogger()



class LightMixTabWidget(QtWidgets.QTabWidget):
	""" TabWidget that houses our various lightMix tabs
	"""
	def __init__(self):
		""" Constructor
		"""
		super(self.__class__, self).__init__()
		self._knob = nuke.thisKnob()
		self._node = nuke.thisNode()
		# setup toolTips/tabs as needed per nodeType
		toolTip = _settings.LIGHTMIX_TOOLTIP
		briefToolTip = _settings.LIGHTMIX_SIMPLE_TOOLTIP
		tabs = _settings.LIGHTMIX_TABS
		if _lightMixUtils.isLightMixFur(self.node):
			tabs = _settings.LIGHTMIX_FUR_TABS
		elif _lightMixUtils.isLightMult(self.node):
			tabs = _settings.LIGHTMULT_TABS
			toolTip = _settings.LIGHTMULT_TOOLTIP
			briefToolTip = _settings.LIGHTMULT_SIMPLE_TOOLTIP
		# generic tooltip for tab widget
		self.setToolTip(briefToolTip)
		# add adjustment tabs
		for tab in tabs:
			currTableWidget = _lightMixTableWidget.LightMixTableWidget(parent=self, name=tab["name"], knob=self.knob, node=self.node)
			containerWidget = QtWidgets.QWidget(self)
			containerWidget.setLayout(QtWidgets.QVBoxLayout())
			containerWidget.layout().addWidget(currTableWidget)
			containerWidget.setToolTip(toolTip)
			self.addTab(containerWidget, tab["name"])
		# add advanced tabs
		self.advancedTab = _advancedTabWidget.LightMixAdvancedWidget(parent=self, knob=self.knob, node=self.node)
		self.advancedTab.refreshRequest.connect(functools.partial(self.refreshTablesAndTabColors))
		self.addTab(self.advancedTab, "advanced")

		# clear layout margins
		if self.layout():
			self.layout().setContentsMargins(0, 0, 0, 0)

		self._previousTabIndex = 0
		self.currentChanged.connect(self._tabWidgetIndexChanged)
		self.setCurrentIndex(0)
		self.setMultiLightTabTextColors(componentsMode=not _lightMixBuild.isMultiLightMode(lightMixNode=self.node))

		self._maxHeight = _settings.LIGHTMIX_TABLE_WIDGET_MAX_HEIGHT
		self._maxAdvancedHeight = _settings.LIGHTMIX_ADVANCED_WIDGET_MAX_HEIGHT
		if _lightMixUtils.isLightMult(self.node):
			self._maxHeight = _settings.LIGHTMULT_TABLE_WIDGET_MAX_HEIGHT
			self._maxAdvancedHeight = _settings.LIGHTMULT_ADVANCED_WIDGET_MAX_HEIGHT
		self.setFixedHeight(self._maxHeight)

		self.updateKnobVisibility()
		self.refreshTablesAndTabColors()


	@property
	def knob(self):
		return self._knob

	@property
	def node(self):
		return self._node


	def _tabWidgetIndexChanged(self, index):
		""" Event handler for changes of current selected tab

			Args:
				index (int): index of the tab that was clicked
		"""
		self.updateKnobVisibility()
		# adjust our widget height if we are shifting into or out of the advanced tab
		if self._previousTabIndex != index and (self.count() - 1) in (index, self._previousTabIndex):
			self.setOverallHeight()
			self.fixLayout()
		# refresh advanced tab if we are on it
		if index == self.count() - 1:
			self.advancedTab.refresh()
		self._previousTabIndex = index


	def setMultiLightTabTextColors(self, componentsMode=False):
		""" Sets the text color for our multiLight tabs

			Keyword Args:
				componentsMode (bool): whether or not to set the colors per componentsMode
		"""
		if componentsMode:
			tabColor = QtGui.QColor("grey")
		else:
			tabColor = QtGui.QColor("{0:08x}".format(int(nuke.toNode("preferences")["UILabelColor"].value())))
		for index in range(self.count() - 2):
			self.tabBar().setTabTextColor(index, tabColor)


	def refreshTablesAndTabColors(self):
		""" Refreshes the tab at given index

			Keyword Args:
				index (int): index of tab to refresh
		"""
		for tabIndex in range(self.count()):
			for lightMixTable in self.widget(tabIndex).findChildren(_lightMixTableWidget.LightMixTableWidget):
				lightMixTable.refresh()
		self.setMultiLightTabTextColors(componentsMode=not _lightMixBuild.isMultiLightMode(lightMixNode=self.node))


	def updateKnobVisibility(self, index=None):
		""" Update the visibility of various Group knobs based on current tab

			Keyword Args:
				index (int): index of tab for which to make knobs visible
		"""
		#if index not specified, just update visibility for our current tab index
		if index is None:
			index = self.currentIndex()
		nodeKnobs = self.node.knobs()
		nodeKnobNames = list(nodeKnobs.keys())
		allVisibilityKnobNames = [knobName for knobName in nodeKnobNames if knobName.endswith("group_visible")]
		# determine list of unused multiLight Knobs
		unusedKnobNames = []
		numNodeLights = _lightMixUtils.numNodeLights(self.node)

		tabs = _settings.LIGHTMIX_TABS
		if _lightMixUtils.isLightMixFur(self.node):
			tabs = _settings.LIGHTMIX_FUR_TABS
		elif _lightMixUtils.isLightMult(self.node):
			tabs = _settings.LIGHTMULT_TABS

		for tab in tabs:
			# ignore shading tab
			if tab.get("name") == "shading":
				continue
			# get multiLight visibility
			for passObj in tab.get("passes"):
				# grab integer from knob prefix
				prefix = passObj.get("name")
				try:
					multiLightNumber = int(prefix.lower().split("multi")[-1])
				except ValueError:
					continue
				# if multiLight is higher than our number of lights, hide the corresponding group knob
				if multiLightNumber >= numNodeLights:
					unusedKnobName = "{0}_group_visible".format(prefix)
					if unusedKnobName in nodeKnobNames:
						unusedKnobNames.append(unusedKnobName)
		visibleKnobNames = list(set(allVisibilityKnobNames) - set(unusedKnobNames))
		visibleKnobs = [nodeKnobs.get(knobName) for knobName in visibleKnobNames]
		hiddenKnobs = [nodeKnobs.get(knobName) for knobName in unusedKnobNames]
		# if this is not the advanced tab...determine precisely which knobs to hide/show
		if index < self.count() - 1:
			# determine our knobPrefix from our currently visible tab name
			currentTabText = str(self.tabText(index))
			knobPrefix = _settings.TAB_NAME_TO_KNOB_PREFIX[currentTabText]
			# get list of visible knobs on our current tab
			if not knobPrefix:
				# SHADING tab - it has no single "knobPrefix" as all knobs on this tab have different prefixes
				matchedVisibilityKnobs = [knob for knob in visibleKnobs if knob.name().split('_')[0] in _settings.LIGHTMIX_SHADING_LAYERS]
			else:
				# otherwise, check that our knobPrefix is in the knob name
				matchedVisibilityKnobs = [knob for knob in visibleKnobs if knobPrefix in knob.name()]
			# get list of visible knobs on all other tabs
			unmatchedVisibilityKnobs = list(set(visibleKnobs) - set(matchedVisibilityKnobs))
			# for each knob on our current tab, set visibility according to "..._group_visible" knob value
			for knob in matchedVisibilityKnobs:
				groupBeginKnob = nodeKnobs.get("{0}_group_begin".format(knob.name().split('_')[0]))
				if groupBeginKnob:
					groupBeginKnob.setVisible(knob.value())
			knobsToHide = unmatchedVisibilityKnobs + hiddenKnobs
		# otherwise, hide ALL visibility knobs when looking at advanced tab
		else:
			knobsToHide = visibleKnobs
		# hide knobs
		for knob in knobsToHide:
			groupBeginKnob = nodeKnobs.get("{0}_group_begin".format(knob.name().split('_')[0]))
			if groupBeginKnob:
				groupBeginKnob.setVisible(False)


	def fixLayout(self):
		""" Fixes layout of our parent/grandparent so that the empty space below knobs is properly filled with spacers
		"""
		parentWidget = self.parentWidget()
		if parentWidget:
			grandparentWidget = parentWidget.parentWidget()
			if grandparentWidget:
				grandparentWidget.layout().setRowStretch(grandparentWidget.layout().rowCount(), 10)


	def setOverallHeight(self):
		""" Sets the height of the widget based on which tab we are looking at (advanced tab is shorter than rest)
		"""
		parentWidget = self.parentWidget()
		if parentWidget:
			# if our current tab is "advanced", set height accordingly
			if self.currentIndex() == self.count() - 1:
				self.setFixedHeight(self._maxAdvancedHeight)
				parentWidget.setFixedHeight(self._maxAdvancedHeight + 10)
			# otherwise we are looking at a Table-based tab, set height accordingly
			else:
				self.setFixedHeight(self._maxHeight)
				parentWidget.setFixedHeight(self._maxHeight + 10)


	def makeUI(self):
		""" Required by Nuke """
		return self


	def updateValue(self):
		""" Required by Nuke """
		pass


	def event(self, e):
		""" catches QEvent.Show events (just after widget is shown) to refresh parents """
		if e.type() == QtCore.QEvent.Show:
			self.setOverallHeight()
			self.fixLayout()
		return super(self.__class__, self).event(e)
