from builtins import str
import re
import nuke
from Qt import QtCore
from Qt import QtGui
from Qt import QtWidgets
from mpc.pyqtUtils import utils as _pyqtUtils
from mpc import (
	jobtools,
	logging,
)
from mpc.tessa import (
	contexts,
	exceptions,
	store,
	uri,
)
from mpc.nuke.compTools.comp.lightMix import (
	utils as _lightMixUtils,
	publishUtils as _lightMixPublishUtils,
)
from mpc.nuke.compTools.comp.lightMix._widgets.ui import lightMixLoadPublishWidget as _lightMixLoadPublishWidget



_log = logging.getLogger()



class LightMixLoadPublishWidget(QtWidgets.QWidget):
	""" Simple widget to allow us to load/save lightMix node publishes
	"""
	def __init__(self, parent=None):
		""" Constructor

			Keyword Args:
				parent (QtWidgets.QWidget): widget under which to add ourselves
		"""
		super(self.__class__, self).__init__(parent)
		self._knob = None
		self._node = None
		# load UI
		self._ui = _lightMixLoadPublishWidget.Ui_LightMixLoadPublishWidget()
		self._ui.setupUi(self)
		# init context
		self.job = None
		self.scene = None
		self.shot = None
		self.assetName = None
		self.assetVersion = None
		self._knob = None
		self._threads = []
		# setup connections
		self._ui.jobLineEdit.textUpdated.connect(self._jobChanged)
		self._ui.sceneLineEdit.textUpdated.connect(self._sceneChanged)
		self._ui.shotLineEdit.textUpdated.connect(self._shotChanged)
		self._ui.assetNameLineEdit.textUpdated.connect(self._assetNameChanged)
		self._ui.assetVersionLineEdit.textUpdated.connect(self._assetVersionChanged)
		# allow user to enter what they wish in assetName field
		self._ui.assetNameLineEdit.constrain = False
		self._ui.assetNameLineEdit.whitespace = False
		self._ui.jobLineEdit.setEnabled(False)
		self._ui.jobWidget.setVisible(False)
		if self.layout():
			self.layout().setContentsMargins(0, 0, 0, 0)

	@property
	def knob(self):
		return self._knob

	@knob.setter
	def knob(self, value):
		self._knob = value

	@property
	def nodeType(self):
		return self._nodeType

	@property
	def node(self):
		return self._node

	@node.setter
	def node(self, value):
		self._node = value
		self._nodeType = _lightMixUtils.getNodeType(self.node)
		self.setTooltips()

	@property
	def assetPath(self):
		return _lightMixUtils.getAssetURI(self.node)

	@property
	def job(self):
		return self._job

	@job.setter
	def job(self, value):
		self._job = value

	@property
	def scene(self):
		return self._scene

	@scene.setter
	def scene(self, value):
		self._scene = value

	@property
	def shot(self):
		return self._shot

	@shot.setter
	def shot(self, value):
		self._shot = value

	@property
	def assetName(self):
		return self._assetName

	@assetName.setter
	def assetName(self, value):
		self._assetName = value

	@property
	def assetVersion(self):
		return self._assetVersion

	@assetVersion.setter
	def assetVersion(self, value):
		if value is not None and not isinstance(value, str):
			value = str(value)
		self._assetVersion = value


	def setContextFromEnv(self):
		""" Sets our job/scene/shot values per our env vars
		"""
		self.job = jobtools.jobName()
		self.scene = jobtools.sceneName()
		self.shot = jobtools.shotName()
		self.assetName = None
		self.assetVersion = None


	def setTooltips(self):
		""" Sets the tooltips for load/publish widget, based on our node type
		"""
		if not self.node:
			return
		jobString = "the job under which to load/save {0} nodes".format(self.nodeType)
		sceneString = "the scene under which to load/save {0} nodes".format(self.nodeType)
		shotString = "the shot under which to load/save {0} nodes".format(self.nodeType)
		nameString = "the name under which to load/save {0} nodes".format(self.nodeType)
		versionString = "the version under which to load/save {0} nodes".format(self.nodeType)
		self._ui.jobLineEdit.setToolTip(jobString)
		self._ui.jobLabel.setToolTip(jobString)
		self._ui.sceneLineEdit.setToolTip(sceneString)
		self._ui.sceneLabel.setToolTip(sceneString)
		self._ui.shotLineEdit.setToolTip(shotString)
		self._ui.shotLabel.setToolTip(shotString)
		self._ui.assetNameLineEdit.setToolTip(nameString)
		self._ui.nameLabel.setToolTip(nameString)
		self._ui.assetVersionLineEdit.setToolTip(versionString)
		self._ui.versionLabel.setToolTip(versionString)


	def refresh(self):
		""" Refreshes navigation UI
		"""
		# if we have no assetPath, set our context to current ENV
		if not self.assetPath:
			self.setContextFromEnv()
		# otherwise parse the current assetPath
		else:
			try:
				assetVersion = uri.toAssetVersion(self.assetPath)
				self.job = assetVersion.context.job.name
				self.scene = assetVersion.context.scene.name
				self.shot = assetVersion.context.shot.name
				self.assetName = assetVersion.name
				self.assetVersion = str(int(assetVersion.version))
			except exceptions.AssetNotFound:
				self.setContextFromEnv()
		# populate our lineEdits with nothing to initialise them
		self._populateJobs()
		self._populateScenes()
		self._populateShots()
		self._populateAssetNames()
		self._populateAssetVersions()
		# query Tessa for pulldown options
		self.getScenes()
		self.getShots()
		self.getAssets()
		self.getAssetVersions()


	def getJobs(self):
		""" Queries Tessa for list of jobs, populates pulldown menu
		"""
		self._populateJobs(jobList=contexts.Facility().findJobs())


	def getScenes(self):
		""" Queries Tessa for list of scenes for our context, populates pulldown menu
		"""
		if self.job:
			self._ui.sceneLineEdit.setEnabled(False)
			queryThread = ContextQueryThread(job=self.job)
			queryThread.finished.connect(self._populateScenes)
			self._threads.append(queryThread)
			queryThread.start()


	def getShots(self):
		""" Queries Tessa for list of shots for our context, populates pulldown menu
		"""
		if self.job and self.scene:
			self._ui.shotLineEdit.setEnabled(False)
			queryThread = ContextQueryThread(job=self.job, scene=self.scene)
			queryThread.finished.connect(self._populateShots)
			self._threads.append(queryThread)
			queryThread.start()


	def getAssets(self):
		""" Queries Tessa for list of lightMix/Mult assets for our context, populates pulldown menu
		"""
		if self.job and self.scene and self.shot:
			self._ui.assetNameLineEdit.setEnabled(False)
			queryThread = ContextQueryThread(job=self.job, scene=self.scene, shot=self.shot)
			queryThread.finished.connect(self._populateAssetNames)
			self._threads.append(queryThread)
			queryThread.start()


	def getAssetVersions(self):
		""" Queries Tessa for list of version numbers for our lightMix/Mult asset, populates pulldown menu
		"""
		if self.job and self.scene and self.shot and self.assetName:
			self._ui.assetVersionLineEdit.setEnabled(False)
			queryThread = ContextQueryThread(
				job=self.job,
				scene=self.scene,
				shot=self.shot,
				name=self.assetName,
			)
			queryThread.finished.connect(self._populateAssetVersions)
			self._threads.append(queryThread)
			queryThread.start()


	def _populateJobs(self, jobList=None):
		""" Populates our jobs lineEdit
		"""
		try:
			allJobs = ["(select)"]
			if jobList:
				allJobs.extend([job.name for job in jobList])
			jobText = self.job or allJobs[0]
			self._ui.jobLineEdit.setValue(jobText)
			self._ui.jobLineEdit.completions = allJobs
		# ignore case that our GUI is deleted (cleared from properties bin) mid-execution
		except RuntimeError:
			pass


	def _populateScenes(self, sceneList=None):
		""" Populates our scenes lineEdit
		"""
		try:
			currentScenes = ["(select)"]
			if self.job and sceneList:
				currentScenes.extend(sorted([scene.name for scene in sceneList]))
			sceneText = self.scene or currentScenes[0]
			self._ui.sceneLineEdit.setValue(sceneText)
			self._ui.sceneLineEdit.completions = currentScenes
			self._ui.sceneLineEdit.setEnabled(True)
		# ignore case that our GUI is deleted (cleared from properties bin) mid-execution
		except RuntimeError:
			pass


	def _populateShots(self, shotList=None):
		""" Populates our shots lineEdit """
		try:
			currentShots = ["(select)"]
			if self.scene and shotList:
				currentShots.extend(sorted([shot.name for shot in shotList]))
			shotText = self.shot or currentShots[0]
			self._ui.shotLineEdit.setValue(shotText)
			self._ui.shotLineEdit.completions = currentShots
			self._ui.shotLineEdit.setEnabled(True)
		# ignore case that our GUI is deleted (cleared from properties bin) mid-execution
		except RuntimeError:
			pass


	def _populateAssetNames(self, assetList=None):
		""" Populates our assetNames lineEdit """
		try:
			currentAssets = ["(select)"]
			if self.shot and assetList:
				currentAssets.extend(sorted([asset.name for asset in assetList]))
			assetNameText = self.assetName or currentAssets[0]
			self._ui.assetNameLineEdit.setValue(assetNameText)
			self._ui.assetNameLineEdit.completions = currentAssets
			self._ui.assetNameLineEdit.setEnabled(True)
		# ignore case that our GUI is deleted (cleared from properties bin) mid-execution
		except RuntimeError:
			pass


	def _populateAssetVersions(self, assetList=None):
		""" Populates our assetVersions lineEdit
		"""
		try:
			currentAssetVersions = ["(select)"]
			if self.assetName:
				#add a "create new" option so that we can publish new stuff!
				currentAssetVersions.insert(0, "(new)")
				if assetList:
					currentAssetVersions.extend([str(int(version)) for version in sorted(assetList, reverse=True)])
			assetVersionText = self.assetVersion or "(select)"
			self._ui.assetVersionLineEdit.setValue(assetVersionText)
			self._ui.assetVersionLineEdit.completions = currentAssetVersions
			self._ui.assetVersionLineEdit.setEnabled(True)
		# ignore case that our GUI is deleted (cleared from properties bin) mid-execution
		except RuntimeError:
			pass


	def _jobChanged(self):
		""" Handles change to job lineEdit - updates scene lineEdit accordingly
		"""
		lineEditValue = self._ui.jobLineEdit.value
		if lineEditValue != self._ui.jobLineEdit.firstCompletion:
			self.job = lineEditValue
		else:
			self.job = None
		self.scene = None
		self.shot = None
		self.assetName = None
		self.assetVersion = None
		self.getScenes()
		self.getShots()
		self.getAssets()
		self.getAssetVersions()


	def _sceneChanged(self):
		""" Handles change to scene lineEdit - updates shot lineEdit accordingly
		"""
		lineEditValue = self._ui.sceneLineEdit.value
		if lineEditValue != self._ui.sceneLineEdit.firstCompletion:
			self.scene = lineEditValue
		else:
			self.scene = None
		self.shot = None
		self.assetName = None
		self.assetVersion = None
		self.getShots()
		self.getAssets()
		self.getAssetVersions()


	def _shotChanged(self):
		""" Handles change to shot lineEdit - updates name lineEdit accordingly
		"""
		lineEditValue = self._ui.shotLineEdit.value
		if lineEditValue != self._ui.shotLineEdit.firstCompletion:
			self.shot = lineEditValue
		else:
			self.shot = None
		self.assetName = None
		self.assetVersion = None
		self.getAssets()
		self.getAssetVersions()


	def _assetNameChanged(self):
		""" Handles change to name lineEdit - updates version lineEdit accordingly
		"""
		lineEditValue = self._ui.assetNameLineEdit.value
		if lineEditValue != self._ui.assetNameLineEdit.firstCompletion:
			self.assetName = lineEditValue
		else:
			self.assetName = None
		self.assetVersion = None
		self.getAssetVersions()


	def _assetVersionChanged(self):
		""" Handles change to version lineEdit - either loads selected version or publishes to new version
		"""
		try:
			values = {}
			values["job"] = self.job
			values["scene"] = self.scene
			values["shot"] = self.shot
			values["assetName"] = self.assetName
			values["node_name"] = self.node.name()
			values["node_type"] = self.nodeType
			#try converting our version to an int - if it fails, we are attempt to create a new version
			newVersion = int(self._ui.assetVersionLineEdit.value)
			#ignore attempts to load the same version again
			if newVersion == self.assetVersion:
				return
			values["assetVersion"] = newVersion
			originalVersion = self.assetVersion
			assetVersionQuestion = """<font>You are about to load {node_type} asset:<br><br>
				{job}/{scene}/{shot}/{assetName}/v{assetVersion}<br><br>
				into the current node ({node_name}).<br><br>
				Would you like to proceed?
				</font>
			""".format(**values)
			assetVersionQuestion = re.sub('\n', "", assetVersionQuestion.strip())
			#USER has cancelled load...revert to prev value
			if not nuke.ask(assetVersionQuestion):
				revert = True
			else:
				self.assetVersion = self._ui.assetVersionLineEdit.value
				revert = not self.loadLightMixVersion()
			if revert:
				assetVersionString = originalVersion or "(select)"
				self._ui.assetVersionLineEdit.setValue(assetVersionString)
				self.assetVersion = self._ui.assetVersionLineEdit.value
		#new value must not be an integer, if not, just set our version to the lineEdit's version
		except ValueError:
			oldVersion = self.assetVersion
			self.assetVersion = self._ui.assetVersionLineEdit.value
			# prompt user if about to publish
			if self._ui.assetVersionLineEdit.value == self._ui.assetVersionLineEdit.firstCompletion:
				assetVersionQuestion = """<font>You are about to publish a new version of {node_type} asset:<br><br>
					{job}/{scene}/{shot}/{assetName}.<br><br>
					Would you like to proceed?
					</font>
				""".format(**values)
				assetVersionQuestion = re.sub('\n', "", assetVersionQuestion.strip())
				if nuke.ask(assetVersionQuestion):
					if self.publishNode():
						try:
							assetVersion = uri.toAssetVersion(self.assetPath)
							self.assetVersion = str(int(assetVersion.version))
							self._ui.assetVersionLineEdit.setValue(self.assetVersion)
						except exceptions.AssetNotFound:
							pass
				else:
					self.assetVersion = oldVersion
					self._ui.assetVersionLineEdit.setValue(self.assetVersion)


	@_pyqtUtils.showWaitCursor
	def loadLightMixVersion(self):
		""" Loads published lightMix (nukeScript) asset into current node

			Returns:
				(bool): True if successful, False otherwise
		"""
		if not (self.job and self.scene and self.shot and self.assetName and self.assetVersion):
			return False
		assetName = self.assetName
		return _lightMixPublishUtils.load(self.node, self.job, self.scene, self.shot, assetName, self.assetVersion)


	@_pyqtUtils.showWaitCursor
	def publishNode(self):
		""" Attempts to publish parent node as a lightMix asset

			Returns:
				(bool): True if successful, False otherwise
		"""
		assetName = self.assetName
		return _lightMixPublishUtils.publish(self.node, self.job, self.scene, self.shot, assetName)



class ContextQueryThread(QtCore.QThread):
	""" QThread subclass to query Tessa for context data in streamlined fashion
	"""
	finished = QtCore.Signal(object)
	def __init__(self, parent=None, job=None, scene=None, shot=None, assetType="lightMix", name=None):
		""" Constructor

			Keyword Args:
				parent (QObject): possible parent widget
				job (str): job under which to query
				scene (str): scene under which to query
				shot (str): shot under which to query
				assetType (str): type of asset for which to query
				name (str): name of asset for which to query
		"""
		super(self.__class__, self).__init__(parent=parent)
		self._job = job
		self._scene = scene
		self._shot = shot
		self._name = name
		self._assetType = assetType

	def run(self):
		""" Queries Tessa for jobs/scenes/shots/assets/assetVersions depending on initialisation
		"""
		if self._job and self._scene and self._shot and self._name:
			data = store.Asset(
				context=contexts.Shot(self._job, self._scene, self._shot),
				assetType=self._assetType,
				name=self._name,
			).findVersions()
		elif self._job and self._scene and self._shot:
			data = store.findAssets(
				context=contexts.Shot(self._job, self._scene, self._shot),
				assetType=self._assetType,
			)
		elif self._job and self._scene:
			data = contexts.Scene(self._job, self._scene).findShots()
		elif self._job:
			data = contexts.Job(self._job).findScenes()
		else:
			data = contexts.Facility().findJobs()
		self.finished.emit(data)
