from builtins import str
import re
from Qt import QtCompat
from Qt import QtCore
from Qt import QtGui
from Qt import QtWidgets

_MINIMUM_LINEEDIT_WIDTH = 36



class NoFocusDrawnDelegate(QtWidgets.QItemDelegate):
	""" Removes focus border from being drawn around contents of our widget """
	def __init__(self, parent=None):
		""" Constructor

			Keyword Args:
				parent (QWidget): our parent widget
		"""
		super(self.__class__, self).__init__(parent)


	def drawFocus(self, painter, option, rect):
		""" Does nothing...so the standard dotted-line border is no longer drawn! """
		pass



class QLineEditWithCompleter(QtWidgets.QLineEdit):
	""" QLineEdit subclass with searchable completion list
	"""
	textUpdated = QtCore.Signal(object)
	def __init__(self, parent=None):
		""" Constructor

			Keyword Args:
				parent (QtCore.QObject): parent object for line edit
		"""
		# init custom vars first
		self._minWidth = _MINIMUM_LINEEDIT_WIDTH
		self._whitespace = True
		self._constrainToCompletion = True
		self._completer = None
		self._completions = []
		self._longestString = None
		self._focusInText = None
		self._value = ""
		self.resize = True
		self.forceWidthToMaxString = False
		# now init super/lineEdit-specific stuff - if done first, events will throw errors trying to lookup attr above
		super(QLineEditWithCompleter, self).__init__(parent)
		self.setFocusPolicy(QtCore.Qt.StrongFocus)
		self.textEdited.connect(self._popupCompleter)

	@property
	def minWidth(self):
		return self._minWidth

	@minWidth.setter
	def minWidth(self, value):
		self._minWidth = value
		self._updateWidth()

	@property
	def completions(self):
		return self._completions

	@completions.setter
	def completions(self, value):
		if isinstance(value, list):
			self._setCompletions(value)
			if self.forceWidthToMaxString:
				self._setWidthToMaxString()

	@property
	def firstCompletion(self):
		if len(self.completions):
			return str(self.completions[0])
		return None

	@property
	def secondCompletion(self):
		if len(self.completions) > 1:
			return str(self.completions[1])
		return None

	@property
	def constrain(self):
		return self._constrainToCompletion

	@constrain.setter
	def constrain(self, value):
		self._constrainToCompletion = value

	@property
	def resize(self):
		return self._resize

	@resize.setter
	def resize(self, value):
		self._resize = value

	@property
	def forceWidthToMaxString(self):
		return self._forceToMaxString

	@forceWidthToMaxString.setter
	def forceWidthToMaxString(self, value):
		self._forceToMaxString = value

	@property
	def value(self):
		return self._value

	@value.setter
	def value(self, string):
		if string and string != self._value:
			self._value = str(string)
			self.setText(self.value)
			self.textUpdated.emit(self.value)


	def setText(self, text):
		# ignore attempts to set our text to the same value it already is
		textStr = text or ""
		if str(self.text()) == textStr:
			return
		# then use the setText method of our super class
		super(QLineEditWithCompleter, self).setText(textStr)
		# finally, update our width for the new text
		self._updateWidth()


	def setValue(self, string):
		""" Sets the value of our widget, without emitting a text_updated signal

			Args:
				string (str): str to set our value to
		"""
		self._value = string
		self.setText(string)


	def _setCompletions(self, completionList):
		""" Sets up the list of available completions for our lineEdit

			Args:
				completionList (list): list of strings of completions
		"""
		if self._completer:
			del self._completer
		self._completions = completionList
		self._completer = SearchableCompleter(self._completions)
		self._completer.setWidget(self)
		self._completer.setCompletionMode(QtWidgets.QCompleter.PopupCompletion)
		self._completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
		self._highlightedCompletion = None
		self._completer.activated.connect(self._completionActivated)


	def _updateWidth(self):
		""" Updates width of lineEdit to best match its contents
		"""
		if not self.resize:
			return
		currentStringWidth = self.fontMetrics().boundingRect(str(self.text())).width() + 8
		idealWidth = max(currentStringWidth, self.minWidth)
		self.setMinimumWidth(idealWidth)
		self.setMaximumWidth(idealWidth)


	def _setWidthToMaxString(self):
		""" Updates width of lineEdit to best match its contents
		"""
		idealWidth = self.minWidth
		if self.completions:
			longestString = max(self.completions, key=len)
			currentStringWidth = self.fontMetrics().boundingRect(longestString).width() + 12
			idealWidth = max(currentStringWidth, self.minWidth)
		self.setMinimumWidth(idealWidth)
		self.setMaximumWidth(idealWidth)


	def _completionActivated(self, string):
		""" Handler for activation (clicks) of a specific completion

			Args:
				string (str): the string which was activated/clicked upon
		"""
		# ignore any model-specific activations - py3 builtins.str does not appear to allow the "[str]" notation
		if isinstance(string, QtCore.QModelIndex):
			return
		self.value = string
		try:
			self._completer.popup().clearFocus()
			# focus on next sibling if it exists
			if self.parentWidget():
				self.parentWidget().focusNextChild()
		except RuntimeError:
			pass


	def _selectedCompletionString(self):
		""" Getter for completion toString

			Returns:
				(str): the selected completion string (returns None if completer is hidden)
		"""
		try:
			if not self._completer or not self._completer.popup() or not self._completer.popup().isVisible():
				return None
			model = self._completer.popup().model()
			selectionModel = self._completer.popup().selectionModel()
			selectedIndices = selectionModel.selectedIndexes()
			selectedText = QtCompat.variantToString(model.data(selectedIndices[0]))
			return str(selectedText)
		except:
			return None


	def keyPressEvent(self, event):
		""" Pops up completer on down/up key press, closes it on Enter/Return/Tab

			Args:
				event (QtCore.QEvent): the event itself
		"""
		if event.key() in [QtCore.Qt.Key_Down, QtCore.Qt.Key_Up]:
			self._popupCompleter()

		modifiers = QtWidgets.QApplication.keyboardModifiers()
		if event.key() in (QtCore.Qt.Key_Enter, QtCore.Qt.Key_Return) or (event.key() == QtCore.Qt.Key_Tab and not modifiers == QtCore.Qt.ShiftModifier):
			self._handleFocusLoss()

		return QtWidgets.QLineEdit.keyPressEvent(self, event)


	def _handleFocusLoss(self):
		""" Handler for loss of focus
		"""
		# limit our value within list of completions, if requested
		if self._constrainToCompletion:
			# if we have selected a completion, set ourselves to it
			if self._selectedCompletionString():
				self.value = self._selectedCompletionString()
			# if our current text matches a completion, set ourselves to it
			elif str(self.text()) in self.completions:
				self.value = str(self.text())
			# if we have limited, set ourselves to it
			elif self._completer and self._completer.model().rowCount() == 1:
				model = self._completer.model()
				index = model.index(0, 0)
				data = QtCompat.variantToString(model.data(index, QtCore.Qt.DisplayRole))
				self.value = data
			# otherwise, if our current text is not from our completions list, set it back!
			else:
				self.setText(str(self.value))
		# otherwise, make sure to set our value to reflect current text(), WHENEVER we lose focus
		else:
			currentText = str(self.text())
			if not self._whitespace:
				if re.search("\s", currentText):
					currentText = re.sub("\s+", "_", currentText.strip())
			self.value = currentText


	def dragEnterEvent(self, event):
		# ignore any text/plain drags that are intended for the Nuke DAG
		if event.mimeData().data("text/plain").data().startswith(_etSettings.ELEMENT_TABLE_DOCS_URL):
			return
		super(QLineEditWithCompleter, self).dragEnterEvent(event)


	def mousePressEvent(self, event):
		""" Handler for mousePress events

			Args:
				event (QtCore.QEvent): the event itself
		"""
		self.selectAll()
		self._popupCompleter()


	def focusOutEvent(self, event):
		""" Handler for focusOut events

			Args:
				event (QtCore.QEvent): the event itself
		"""
		self._handleFocusLoss()
		return QtWidgets.QLineEdit.focusOutEvent(self, event)


	def _popupCompleter(self, completionPrefix=""):
		""" Pops up our completer, using the provided prefix

			Keyword Args:
				completionPrefix (str): string upon which to perform completion give our list of completions
		"""
		if self._completer:
			self._completer.filterCompletions(completionPrefix)
			self._completer.complete()
			popup = self._completer.popup()
			if not popup.isVisible():
				return
			# set a fixed width on popup to ensure all text can be seen
			metrics = popup.fontMetrics()
			visibleCompletions = self._completer.model().stringList()
			textWidth = max([metrics.boundingRect(string).width() for string in visibleCompletions])
			framePadding = 12
			popupWidth = textWidth + framePadding
			if popup.verticalScrollBar() and popup.verticalScrollBar().isVisible():
				popupWidth += 20
			popup.setFixedWidth(popupWidth)
			# look for our current text in our completions list, scroll to it/set our current index if found
			if QtCompat.__binding__ in ("PySide2", "PyQt5"):
				try:
					index = visibleCompletions.index(self.text())
				except ValueError:
					index = -1
			else:
				index = visibleCompletions.indexOf(self.text())
			if index != -1:
				modelIndex = popup.model().index(index, 0)
				popup.setCurrentIndex(modelIndex)
				popup.scrollTo(modelIndex, hint=QtWidgets.QAbstractItemView.PositionAtCenter)



class SearchableCompleter(QtWidgets.QCompleter):
	""" QCompleter subclass with searchability
	"""
	def __init__(self, completions, parent=None):
		""" Constructor

			Args:
				completions (list): list of strings of possible completions

			Keyword Args:
				parent (QObject): parent object (lineEdit)
		"""
		self._completions = completions
		super(SearchableCompleter, self).__init__(self._completions, parent=parent)


	def filterCompletions(self, completionText):
		comparisonText = str(completionText).lower()
		comparisonRegex = re.compile(r".*{0}.*".format(".*".join(comparisonText.split())))
		filteredCompletions = [completion for completion in self._completions if comparisonRegex.match(completion.lower())]
		self.model().setStringList(filteredCompletions)
