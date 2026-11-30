from builtins import str
import nuke
from Qt import QtCompat
from Qt import QtCore
from Qt import QtGui
from Qt import QtWidgets
from mpc.pyqtUtils import utils as _pyqtUtils
from mpc.nuke.compTools.comp.lightMix import (
	build as _lightMixBuild,
	utils as _lightMixUtils,
	callbacks as _lightMixCallbacks,
	_settings,
)
from mpc.nuke.compTools.comp.lightMix._widgets.ui import lightMixAdvancedWidget as _lightMixAdvancedWidget

import mpc.logging



_log = mpc.logging.getLogger()



class LightMixAdvancedWidget(QtWidgets.QWidget):
	""" TabWidget that houses our various lightMix tabs
	"""
	refreshRequest = QtCore.Signal()
	def __init__(self, parent=None, knob=None, node=None):
		""" Constructor
		"""
		super(self.__class__, self).__init__(parent)
		self._knob = knob
		self._node = node
		# load UI
		self._ui = _lightMixAdvancedWidget.Ui_LightMixAdvancedWidget()
		self._ui.setupUi(self)
		# connections
		self._ui.buildMissingLightsPushButton.clicked.connect(self._buildMissingLightsClicked)
		self._ui.setToStreamLightsPushButton.clicked.connect(self._setToStreamLightsClicked)
		self._ui.multiLightsRadioButton.clicked.connect(self._multiLightsModeClicked)
		self._ui.componentsRadioButton.clicked.connect(self._componentsModeClicked)
		self._ui.createChildPushButton.clicked.connect(self._createChildClicked)
		# tooltips
		self._ui.buildMissingLightsPushButton.setToolTip("<font><b>build missing</b><br>click to build the missing multiLights</font>")
		self._ui.shadingModelGroupBox.setToolTip("""
			<font><b>shading model</b><br>
			click 'multiLight' to put this node into multiLight mode.<br>
			click 'components' to put this node into components mode.
			</font>
		""")
		self._ui.numNodeLightsLabel.setToolTip("number of lights represented inside this node")
		self._ui.nodeLabel.setToolTip("number of lights represented inside this node")
		self._ui.numStreamLightsLabel.setToolTip("number of lights within this node's input stream")
		self._ui.streamLabel.setToolTip("number of lights within this node's input stream")
		self._ui.createChildPushButton.setToolTip("click to create child with knobs expressioned to this node")
		# hide shadingModelWidget from lightMult nodes
		self._ui.shadingModelWidget.setVisible(not _lightMixUtils.isLightMult(self.node))
		# pass knob/node through to our loadPublishWidget
		self._ui.loadPublishWidget.knob = self.knob
		self._ui.loadPublishWidget.node = self.node
		self.refresh()

	@property
	def knob(self):
		return self._knob

	@property
	def node(self):
		return self._node

	@property
	def numNodeLights(self):
		""" Determines number of lights currently represented in lightMix node

			Returns:
				(int): number of lights currently in node
		"""
		return _lightMixUtils.numNodeLights(lightMixNode=self.node)

	@property
	def numStreamLights(self):
		""" Determines number of lights currently represented in lightMix node's stream

			Returns:
				(int): number of lights currently in stream
		"""
		return _lightMixUtils.numStreamLights(lightMixNode=self.node)


	@_pyqtUtils.showWaitCursor
	def _buildMissingLightsClicked(self, value=None):
		""" Handles clicks to "build missing" button - adds missing lights to inside of node

			Arguments:
				value: dummy argument, as showWaitCursor expects one
		"""
		numMissingLights = min(_settings.LIGHTMIX_MAX_NUM_LIGHTS, self.numStreamLights) - self.numNodeLights
		if numMissingLights > 0:
			_lightMixCallbacks.removeCallbacks()
			_lightMixBuild.addLights(self.node, numLights=numMissingLights)
			_lightMixCallbacks.addCallbacks()
			self.refresh(refreshPublishWidget=False)
			self.refreshRequest.emit()


	@_pyqtUtils.showWaitCursor
	def _componentsModeClicked(self, value=None):
		""" Handles clicks to "components" radio button - adds missing lights to inside of node

			Arguments:
				value: dummy argument, as showWaitCursor expects one
		"""
		_lightMixBuild.setShadingMode(lightMixNode=self.node, multiLightMode=False)
		self.refreshRequest.emit()


	@_pyqtUtils.showWaitCursor
	def _createChildClicked(self, value=None):
		""" Handles clicks to "create child" button - creates a child node expressioned to current node

			Arguments:
				value: dummy argument, as showWaitCursor expects one
		"""
		_lightMixBuild.createExpressionedChild(node=self.node)


	@_pyqtUtils.showWaitCursor
	def _multiLightsModeClicked(self, value=None):
		""" Handles clicks to "multiLights" radio button - adds missing lights to inside of node

			Arguments:
				value: dummy argument, as showWaitCursor expects one
		"""
		_lightMixBuild.setShadingMode(lightMixNode=self.node, multiLightMode=True)
		self.refresh(refreshPublishWidget=False)
		self.refreshRequest.emit()


	@_pyqtUtils.showWaitCursor
	def _setToStreamLightsClicked(self, value=None):
		""" Handles clicks to "build missing" button - adds missing lights to inside of node

			Arguments:
				value: dummy argument, as showWaitCursor expects one
		"""
		if self.numNodeLights != self.numStreamLights:
			_lightMixUtils.setNumVisibleLights(self.node, numLights=self.numStreamLights)
			self.refresh(refreshPublishWidget=False)
			self.refreshRequest.emit()


	def refresh(self, refreshPublishWidget=True):
		""" Refreshes the UI on the advanced tab """
		self._ui.numNodeLightsLabel.setText(str(self.numNodeLights))
		self._ui.numStreamLightsLabel.setText(str(self.numStreamLights))
		# only show our "build missing lights" button if applicable
		self._ui.buildMissingLightsPushButton.setVisible(_lightMixUtils.isLightMix(self.node) and self.numStreamLights > self.numNodeLights and self.numNodeLights < _settings.LIGHTMIX_MAX_NUM_LIGHTS)
		self._ui.setToStreamLightsPushButton.setVisible(_lightMixUtils.isLightMult(self.node) and self.numStreamLights and self.numStreamLights != self.numNodeLights)
		if _lightMixUtils.isLightMix(self.node):
			multiLightMode = _lightMixBuild.isMultiLightMode(lightMixNode=self.node)
			self._ui.multiLightsRadioButton.setChecked(multiLightMode)
			self._ui.componentsRadioButton.setChecked(not multiLightMode)
		if refreshPublishWidget:
			self._ui.loadPublishWidget.refresh()
