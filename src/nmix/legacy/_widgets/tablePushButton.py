from Qt import QtCompat
from Qt import QtCore
from Qt import QtGui
from Qt import QtWidgets
from mpc.nuke.compTools.comp.lightMix import utils as _lightMixUtils


_TABLE_PUSHBUTTON_PROPERTIES = [
	"yellowOrange",
	"yellowOrangeDisabled",
	"blue",
	"red",
	"clear",
	"clearDisabled",
	"purple",
	"purpleDisabled",
	"green",
	"greenDisabled",
]
_TABLE_PUSHBUTTON_ICONS = {}
for prop in _TABLE_PUSHBUTTON_PROPERTIES:
	_TABLE_PUSHBUTTON_ICONS[prop] = ":/lightMix/tableIcons/{}".format(prop)

_TABLE_PUSHBUTTON_STYLESHEET = """
	QPushButton {{
		font-weight: bold;
		border: 0;
		background-image: none;
	}}
	QPushButton[yellowOrange="true"] {{
		image: url({yellowOrange});
	}}
	QPushButton[yellowOrangeDisabled="true"] {{
		image: url({yellowOrangeDisabled});
	}}
	QPushButton[blue="true"] {{
		image: url({blue});
	}}
	QPushButton[red="true"] {{
		image: url({red});
	}}
	QPushButton[clear="true"] {{
		image: none;
	}}
	QPushButton[clearDisabled="true"] {{
		image: url({clearDisabled});
	}}
	QPushButton[purple="true"] {{
		image: url({purple});
	}}
	QPushButton[purpleDisabled="true"] {{
		image: url({purpleDisabled});
	}}
	QPushButton[green="true"] {{
		image: url({green});
	}}
	QPushButton[greenDisabled="true"] {{
		image: url({greenDisabled});
	}}
""".format(**_TABLE_PUSHBUTTON_ICONS)
#""".format(*(":/lightMix/tableIcons/{}".format(prop) for prop in _TABLE_PUSHBUTTON_PROPERTIES))



class LightMixTablePushButton(QtWidgets.QPushButton):
	""" Button that displays info about/allows us to control a given lightMix knob """
	cellWidgetClicked = QtCore.Signal()
	jumpIn = QtCore.Signal()
	toggleCollapse = QtCore.Signal()
	collapseAll = QtCore.Signal()
	expandAll = QtCore.Signal()
	allToFile = QtCore.Signal()
	allToDefault = QtCore.Signal()
	def __init__(self, parent=None, text=None, row=None, col=None, node=None):
		""" Constructor

			Keyword Args:
				text (string): button's text
				row (int): button's corresponding table row
				col (int): button's corresponding table column
		"""
		super(self.__class__, self).__init__(parent)
		self._editable = True
		self._text = text
		self.setText(self._text)
		self._row = row
		self._col = col
		self._node = node
		self._value = False
		self.clicked.connect(self._clicked)
		self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
		self.customContextMenuRequested.connect(self._contextMenu)
		self.setStyleSheet(_TABLE_PUSHBUTTON_STYLESHEET)
		if self.row == 0:
			self._enabledProperty = "yellowOrange"
			self._disabledProperty = "clear"
		elif self.row == 1:
			self._enabledProperty = "blue"
			self._disabledProperty = "clear"
		elif self.row == 2:
			self._enabledProperty = "red"
			self._disabledProperty = "clear"
		elif self.row == 3:
			self._enabledProperty = "yellowOrange"
			self._disabledProperty = "yellowOrangeDisabled"
		elif self.row == 4:
			self._editable = False
			self._enabledProperty = "purple"
			self._disabledProperty = "purpleDisabled"


	def _contextMenu(self, point):
		""" ContextMenu for right-clicks on a table button

			Args:
				point (QPoint): point that was right-clicked
		"""
		menu = QtWidgets.QMenu()
		# add "jump in" option for lightMix nodes
		if self._node and _lightMixUtils.isLightMix(self._node):
			jumpInAction = menu.addAction("Jump in")
			jumpInAction.triggered.connect(self.jumpIn)
		# add "all to file" option for published nodes
		if _lightMixUtils.getAssetURI(self._node):
			allToFileAction = menu.addAction("Set all to file")
			allToFileAction.triggered.connect(self.allToFile)
		allToDefaultAction = menu.addAction("Set all to default")
		allToDefaultAction.triggered.connect(self.allToDefault)
		# add "Collapse/Expand" options for lightMix nodes
		if self._node and _lightMixUtils.isLightMix(self._node):
			toggleGroupBegin = menu.addAction("Collapse/Expand knob group")
			toggleGroupBegin.triggered.connect(self.toggleCollapse)
			collapseGrade = menu.addAction("Collapse all knob groups")
			collapseGrade.triggered.connect(self.collapseAll)
			expandGrade = menu.addAction("Expand all knob groups")
			expandGrade.triggered.connect(self.expandAll)
		# create and exec menu
		menu.exec_(self.mapToGlobal(point))

	@property
	def row(self):
		return self._row

	@property
	def col(self):
		return self._col

	@property
	def value(self):
		return self._value

	@value.setter
	def value(self, input):
		""" Sets our button's _value, updates styleSheet to reflect new _value """
		self._value = input
		if self.value:
			self.setProperty(self._enabledProperty, QtCompat.toVariant(True))
			self.setProperty(self._disabledProperty, QtCompat.toVariant(False))
		else:
			self.setProperty(self._enabledProperty, QtCompat.toVariant(False))
			self.setProperty(self._disabledProperty, QtCompat.toVariant(True))
		self.style().unpolish(self)
		self.style().polish(self)


	def setPurple(self):
		""" Sets our button to a purple state """
		self.setProperties("purple", "purpleDisabled")


	def setClear(self):
		""" Sets our button to a clear state """
		self.setProperties("clear", "clearDisabled")


	def setFullClear(self):
		""" Sets our button to a full clear state """
		self.setProperties("clear", "clear")


	def setGreen(self):
		""" Sets our button to a green state """
		self.setProperties("green", "greenDisabled")


	def setYellowOrange(self):
		""" Sets our button to a yellow/orange state """
		self.setProperties("yellowOrange", "yellowOrangeDisabled")


	def setProperties(self, disabledProperty, enabledProperty):
		self._disabledProperty = disabledProperty
		self._enabledProperty = enabledProperty
		# clear out any existing properties set
		for propertyName in _TABLE_PUSHBUTTON_PROPERTIES:
			if propertyName not in (disabledProperty, enabledProperty):
				self.setProperty(propertyName, QtCompat.toVariant(False))
		self.value = self._value


	def toggle(self):
		""" Toggles button's current value """
		if self._editable:
			self.value = not self.value


	def _clicked(self):
		""" Event handler for clicks on button """
		self.toggle()
		self.cellWidgetClicked.emit()


	def focusOutEvent(self, e):
		""" Handles focusOutEvents from our button """
		# if we have focussed out from row 1 (our "solo" row), using the keyboard, toggle ourselves and emit a clicked signal to trigger our parent knob
		if self.row == 1:
			if e.reason() in [QtCore.Qt.TabFocusReason, QtCore.Qt.BacktabFocusReason]:
				self.toggle()
				self.cellWidgetClicked.emit()
		return super(self.__class__, self).focusOutEvent(e)


	def focusInEvent(self, e):
		""" Handles focusInEvents from our button """
		# if we have focussed in to row 1 (our "solo" row), using the keyboard, toggle ourselves and emit a clicked signal to trigger our parent knob
		if self.row == 1:
			if e.reason() in [QtCore.Qt.TabFocusReason, QtCore.Qt.BacktabFocusReason]:
				self.toggle()
				self.cellWidgetClicked.emit()
		return super(self.__class__, self).focusInEvent(e)


	def keyPressEvent(self, e):
		""" Handles keyPressEvents from our button """
		# toggle button if user hits enter/return
		if e.key() in [QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter]:
			self.toggle()
			self.cellWidgetClicked.emit()
		return super(self.__class__, self).keyPressEvent(e)
