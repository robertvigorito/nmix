from builtins import str
from builtins import range
import nuke
import math
import re
from xml.etree import ElementTree as _xmlTree
from xml.dom.minidom import parseString as _parseXmlString
from Qt import QtCore
from mpc.ripple import rippleStorage as _rippleStorage
from mpc.tessa import (
	contexts as _contexts,
	sources as _sources,
	store as _store,
	uri as _uri,
)
from mpc.nuke.compTools.comp.lightMix import (
	build as _lightMixBuild,
	callbacks as _lightMixCallbacks,
	utils as _lightMixUtils,
	_settings,
)



def _getAssetType(node):
	""" Returns string for Tessa assetType corresponding to given node

		Args:
			node (nuke.nodes): node to check for assetType

		Returns:
			(str): string representing name of Tessa assetType, or None
	"""
	if _lightMixUtils.isLightMix(node):
		return "lightMix"
	if _lightMixUtils.isLightMult(node):
		return "lightMult"
	return None


def _getXmlValue(stringValue):
	""" Determines nuke knob value based on string value from an xml file

		Args:
			stringValue (str): a string representation of a nuke knob value, as stored in an xml file

		Returns:
			value (float/list): float or list of floats, depending upon input
	"""
	try:
		value = float(stringValue)
	except ValueError:
		stringValue = re.sub("\[|\]", "", stringValue)
		value = [float(item) for item in stringValue.split(",")]
	return value


def _setKnobsFromXml(node, xmlPath):
	""" Sets knob values for given node using file located at xmlPath

		Args:
			node (nuke.nodes): node for which to set knob values
			xmlPath (string): file path to xml file from which to populate node
	"""
	tree = _xmlTree.parse(xmlPath)
	root = tree.getroot()
	multiLights = list(root)[0]
	#read numLights from root tag if it is there...otherwise guess
	try:
		numLights = int(root.get("numLights"))
	#handle case that numLights is non-existent or a non-int
	except TypeError as ValueError:
		highestAdjustedLight = max([int(multiLight.get("number")) for multiLight in list(multiLights)])
		numLights = max(_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS, highestAdjustedLight + 1)
	node["numLights"].setValue(numLights)
	for multiLight in list(multiLights):
		for setting in list(multiLight):
			linkKnobName = "multi{0}_{1}".format(multiLight.get("number"), setting.get("name"))
			fileKnobName = "multi{0}_{1}_file".format(multiLight.get("number"), setting.get("name"))
			if not node.knobs().get(linkKnobName) or not node.knobs().get(fileKnobName):
				continue
			keys = list(setting)
			if not len(keys):
				continue
			isAnimated = keys[0].get("frame") is not None
			if not isAnimated:
				value = _getXmlValue(keys[0].get("value"))
				for knobName in [linkKnobName, fileKnobName]:
					node[knobName].setValue(value)
			else:
				animationKeys = [[], [], [], []]
				#build up list(s) of AnimationKey objects
				for key in keys:
					value = _getXmlValue(key.get("value"))
					try:
						frame = float(key.get("frame"))
					except TypeError:
						continue
					if isinstance(value, list):
						for index, item in enumerate(value):
							animationKeys[index].append(nuke.AnimationKey(frame, item))
					else:
						animationKeys[0].append(nuke.AnimationKey(frame, value))
				#set knob values by adding key list to their animation
				for knobName in [linkKnobName, fileKnobName]:
					nonEmptyLists = [keyList for keyList in animationKeys if len(keyList)]
					if len(nonEmptyLists) > 1:
						node[linkKnobName].setSingleValue(False)
						node[fileKnobName].setSingleValue(False)
					for index, animationKeyList in enumerate(animationKeys):
						if not len(animationKeyList):
							continue
						node[linkKnobName].setAnimated(index)
						node[fileKnobName].setAnimated(index)
						node[knobName].animation(index).addKey(animationKeyList)


def _getXMLString(node):
	""" Builds an XML file that can be read by Katana to adjust gaffer values

		Args:
			node (nuke.nodes): node for which to build XML file

		Keyword Args:
			firstFrame (int): first frame for which to build XML file
			lastFrame (int): last frame for which to build XML file

		Returns:
			(str): string representing XML data
	"""
	top = _xmlTree.Element("lightMult")
	top.set("numLights", str(int(node["numLights"].value())))
	multiLightGroup = _xmlTree.SubElement(top, "multiLights")
	for lightNumber in range(_lightMixUtils.numNodeLights(node)):
		multiLightTag = None
		for knobPrefix in list(_settings.LIGHTMULT_LINKED_KNOB_LABEL_TO_NAME.keys()):
			knobName = "multi{0}_{1}".format(lightNumber, knobPrefix)
			linkKnob = node.knobs().get(knobName)
			#ignore if linkKnob doesn't exist
			if not linkKnob or _lightMixUtils.knobIsDefault(linkKnob):
				continue
			#ignore if sourceKnob's value is default
			sourceKnob = node[knobName]
			if multiLightTag is None:
				multiLightTag = _xmlTree.SubElement(multiLightGroup, "multiLight")
				multiLightTag.set("number", str(lightNumber))
			setting = _xmlTree.SubElement(multiLightTag, "setting")
			setting.set("name", linkKnob.label())
			#for non-animated knobs, add a single value, and we're done
			if not sourceKnob.isAnimated():
				keyFrame = _xmlTree.SubElement(setting, "key")
				keyFrame.set("value", str(sourceKnob.value()))
			#otherwise bake out all values between first and last keyframes (truncated by input first/last frame values)
			else:
				#for expressioned knobs iterate thru entire script range (values can change on any frame!)
				if sourceKnob.hasExpression():
					keyFrameNumbers = [nuke.root()["first_frame"].value(), nuke.root()["last_frame"].value()]
				#otherwise, for animated knobs, get first and last keyframe values
				else:
					if sourceKnob.singleValue():
						keyFrameNumbers = [list(sourceKnob.animation(0).keys())[0].x, list(sourceKnob.animation(0).keys())[-1].x]
					else:
						keyFrameNumbers = []
						for index in range(4):
							if sourceKnob.animation(index):
								keyFrameNumbers.extend([list(sourceKnob.animation(index).keys())[0].x, list(sourceKnob.animation(index).keys())[-1].x])
				firstKeyFrame = int(math.floor(min(keyFrameNumbers)))
				lastKeyFrame = int(math.ceil(max(keyFrameNumbers)))
				#add "key" tag to Xml for each keyframe
				for frameNumber in range(firstKeyFrame, lastKeyFrame + 1):
					keyFrame = _xmlTree.SubElement(setting, "key")
					keyFrame.set("value", str(sourceKnob.valueAt(frameNumber)))
					keyFrame.set("frame", str(frameNumber))
	xml = _parseXmlString(_xmlTree.tostring(top))
	return xml.toprettyxml()


def publish(lightMixNode, job, scene, shot, assetName):
	"""
		Args:
			node (nuke.nodes): node to publish
			assetName (str): name of asset to which to publish

		Returns:
			(bool): True if successful, False otherwise
	"""
	assetType = _getAssetType(lightMixNode)
	#deselect all nodes
	selectedNodes = nuke.selectedNodes()
	for node in selectedNodes:
		node.setSelected(False)
	#select our node
	lightMixNode.setSelected(True)
	#copy the node to a temporary nk script path
	tempNukeScriptName = "{0}.nk".format(assetName)
	rippleObj = _rippleStorage.RippleStorage(name=assetType)
	nukeScriptPath = rippleObj.getTempFileName(tempNukeScriptName)
	nuke.nodeCopy(nukeScriptPath)
	#deselect our node, reselect prev selections
	lightMixNode.setSelected(False)
	for node in selectedNodes:
		node.setSelected(True)
	releaseContext = _contexts.Shot(job, scene, shot)
	if _lightMixUtils.isLightMix(lightMixNode):
		#create a nukeScript asset to house the .nk file
		lightMixAsset = _store.ReleaseItem(
			source=_sources.file(nukeScriptPath),
			context=releaseContext,
			assetType=_getAssetType(lightMixNode),
			name=assetName,
		)
		manager = _store.release(lightMixAsset)
	#otherwise construct a "lightMult" asset and stuff in the xml file as well
	elif _lightMixUtils.isLightMult(lightMixNode):
		#create XML file to _store package-agnostic data
		tempXmlFileName = "{0}.xml".format(assetName)
		xmlPath = rippleObj.getTempFileName(tempXmlFileName)
		xmlFileObj = open(xmlPath, "w")
		xmlFileObj.write(_getXMLString(lightMixNode))
		xmlFileObj.close()
		#release XML file using Tessa
		lightMultAsset = _store.ReleaseItem(
			source=_sources.file(xmlPath),
			context=releaseContext,
			assetType=_getAssetType(lightMixNode),
			name=assetName,
		)
		manager = _store.release([lightMultAsset])
	releasedAsset = manager.dispatched()[0]
	nuke.Undo.begin()
	nuke.Undo.name("set {0} asset to v{1}".format(lightMixNode.name(), int(releasedAsset.version)))
	_lightMixCallbacks.removeCallbacks()
	#copy our local data to the "_file" knobs
	_lightMixUtils.copyLocalDataToFileKnobs(lightMixNode)
	lightMixNode["_assetURI"].setValue(_uri.fromAssetVersion(releasedAsset))
	_lightMixCallbacks.addCallbacks()
	nuke.Undo.end()
	return True


def load(node, job, scene, shot, name, version):
	""" Calls the appropriate function based on input node

		Args:
			node (nuke.nodes): node into which to load given lightMix/Mult
			job (str): job for corresponding asset
			scene (str): scene for corresponding asset
			shot (str): shot for corresponding asset
			name (str): name for corresponding asset
			version (int): version for corresponding asset
	"""
	if _lightMixUtils.isLightMix(node):
		func = _loadLightMixNode
	else:
		func = _loadLightMultNode
	return func(node, job, scene, shot, name, version)


def _loadLightMixNode(lightMixNode, job, scene, shot, name, version):
	""" Loads the given lightMix/Mult asset into given node

		Args:
			lightMixNode (nuke.nodes): node into which to load given lightMix asset
			job (str): job for corresponding asset
			scene (str): scene for corresponding asset
			shot (str): shot for corresponding asset
			name (str): name for corresponding asset
			version (int): version for corresponding asset
	"""
	assetVersion = _store.Asset(context=_contexts.Shot(job, scene, shot), assetType=_getAssetType(lightMixNode), name=name).gather(version)
	nukeScriptPath = str(assetVersion.fullPaths[0])
	_lightMixCallbacks.removeCallbacks()
	nuke.Undo.begin()
	nuke.Undo.name("load v{0} into {1}".format(str(version), lightMixNode.name()))
	selectedNodes = nuke.selectedNodes()
	for node in selectedNodes:
		node.setSelected(False)
	lightMixNode.setSelected(True)
	nuke.nodePaste(nukeScriptPath)
	pastedNodes = nuke.selectedNodes()
	pastedLightMix = pastedNodes[0] if len(pastedNodes) == 1 else None
	if not pastedLightMix:
		for node in pastedNodes:
			nuke.delete(node)
	else:
		prevX, prevY = lightMixNode.xpos(), lightMixNode.ypos()
		nuke.delete(lightMixNode)
		pastedLightMix.setXYpos(prevX, prevY)
		#copy data into "_file" knobs just to be sure...
		_lightMixUtils.copyLocalDataToFileKnobs(pastedLightMix)
		pastedLightMix["_assetURI"].setValue(_uri.fromAssetVersion(assetVersion))
		#run our startupCheck callback (not triggered for nuke.nodePaste calls)
		_lightMixCallbacks.lightMixStartupCheck(node=pastedLightMix)
	#end this undo stack
	nuke.Undo.end()
	_lightMixCallbacks.addCallbacks()
	if pastedLightMix:
		pastedLightMix.showControlPanel()
	for node in selectedNodes:
		if node:
			node.setSelected(True)
	return True


def _loadLightMultNode(lightMultNode, job, scene, shot, name, version):
	""" Loads the given lightMult asset into given node

		Args:
			lightMultNode (nuke.nodes): node into which to load given lightMult
			job (str): job for corresponding asset
			scene (str): scene for corresponding asset
			shot (str): shot for corresponding asset
			name (str): name for corresponding asset
			version (int): version for corresponding asset
	"""
	assetVersion = _store.Asset(context=_contexts.Shot(job, scene, shot), assetType=_getAssetType(lightMultNode), name=name).gather(version)
	xmlPath = str(assetVersion.fullPaths[0])
	_lightMixCallbacks.removeCallbacks()
	nuke.Undo.begin()
	nuke.Undo.name("load v{0} into {1}".format(str(version), lightMultNode.name()))
	selectedNodes = nuke.selectedNodes()
	for node in selectedNodes:
		node.setSelected(False)
	lightMultNode.setSelected(True)
	newLightMultNode = _lightMixBuild.createLightMixNode(type="lightMult")
	_setKnobsFromXml(newLightMultNode, xmlPath)
	newLightMultNode.setXYpos(lightMultNode.xpos(), lightMultNode.ypos())
	lightMultNodeName = lightMultNode.name()
	nuke.delete(lightMultNode)
	newLightMultNode.setName(lightMultNodeName)
	#copy data into "_file" knobs just to be sure...
	_lightMixUtils.copyLocalDataToFileKnobs(newLightMultNode)
	newLightMultNode["_assetURI"].setValue(_uri.fromAssetVersion(assetVersion))
	#end this undo stack
	nuke.Undo.end()
	newLightMultNode.showControlPanel()
	for node in selectedNodes:
		if node:
			node.setSelected(True)
	_lightMixCallbacks.addCallbacks()
	return True
