from __future__ import absolute_import
from builtins import range
import nuke
import re
from . import _settings



def isLightMix(node):
	""" Test function to determine if input is a lightMix node

		Args:
			node (node): node to test

		Returns:
			(bool): True if node is a lightMix node, False otherwise
	"""
	return node.Class() == "Group" and "lightMix" in node.knobs()


def isLightMixFur(node):
	""" Test function to determine if input is a lightMix node

		Args:
			node (node): node to test

		Returns:
			(bool): True if node is a lightMix node, False otherwise
	"""
	return isLightMix(node) and node["lightMix"].label() == "lightMixFur"


def isLightMult(node):
	""" Test function to determine if input is a lightMix node

		Args:
			node (node): node to test

		Returns:
			(bool): True if node is a lightMix node, False otherwise
	"""
	return node.Class() in ["lightMult", "Group"] and "lightMult" in node.knobs()


def getNodeType(node):
	""" Returns string for Tessa assetType corresponding to given node

		Args:
			node (nuke.nodes): node to check for assetType

		Returns:
			(str): string representing name of Tessa assetType, or None
	"""
	if isLightMixFur(node):
		return "lightMixFur"
	if isLightMix(node):
		return "lightMix"
	if isLightMult(node):
		return "lightMult"
	return None


def numNodeLights(lightMixNode=None):
	""" Determines how many lights are represented within node

		Keyword Args:
			lightMixNode (Node): node for which to determine number of numLights

		Returns:
			numLights (int): number of lights represented within node
	"""
	lightMixNode = lightMixNode or nuke.thisGroup()
	if not lightMixNode:
		return 0
	if isLightMult(lightMixNode):
		return int(lightMixNode["numLights"].value())
	knobPrefix = "multi"
	nodeKnobs = lightMixNode.knobs()
	knownKnobName = "gain"
	numLights = 0
	for lightNum in range(_settings.LIGHTMIX_MAX_NUM_LIGHTS):
		knobName = "{0}{1}_{2}".format(knobPrefix, lightNum, knownKnobName)
		linkKnob = nodeKnobs.get(knobName)
		if linkKnob and linkKnob.getLink():
			numLights += 1
	return numLights


def setNumVisibleLights(lightMixNode=None, numLights=None):
	""" Sets the number of visible (in GUI) lights for given node

		Keyword Args:
			node (nuke.nodes.*): lightMult node for which to set number of visible lights
			numLights (int): number of lights to make visible
	"""
	lightMixNode = lightMixNode or nuke.thisNode()
	if any([not lightMixNode, not isLightMult(lightMixNode), not numLights, numLights > _settings.LIGHTMIX_MAX_NUM_LIGHTS]):
		return
	lightMixNode["numLights"].setValue(numLights)


def numStreamLights(lightMixNode=None):
	""" Determines number of lights currently represented in lightMix node's stream

		Keyword Args:
			lightMixNode (Node): node for which to determine number of stream lights

		Returns:
			(int): number of lights currently in stream
	"""
	numLights = 0
	inputNode = lightMixNode.input(0)
	#try to grab numLights from set of input channels
	if not inputNode:
		return numLights
	lightNumbers = []
	for layerName in nuke.layers(inputNode):
		if re.match(r"^(diff|spec)Multi[0-9]*$", layerName):
			try:
				#number of lights in stream is highest multi chan number + 1 (i.e. diffMulti5 is highest? total lights is 6)
				lightNumber = int(layerName.split("Multi")[-1]) + 1
				lightNumbers.append(lightNumber)
			except ValueError:
				continue
	if len(lightNumbers):
		numLights = max(lightNumbers)
	return numLights


def copyLocalDataToFileKnobs(node=None):
	""" Copies data from "local" knob (linked grading knob) to "_file" knob for future reference

		Keyword Args:
			node (node): node for which to copy knob values from "local" to "_file" knobs
	"""
	if not node:
		return
	if isLightMix(node):
		knobNames = list(_settings.LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME.keys())
		tabs = _settings.LIGHTMIX_TABS
		if isLightMixFur(node):
			tabs = _settings.LIGHTMIX_FUR_TABS
	else:
		knobNames = list(_settings.LIGHTMULT_LINKED_KNOB_LABEL_TO_NAME.keys())
		tabs = _settings.LIGHTMULT_TABS
	passNames = [passObj.get("name") for tab in tabs for passObj in tab.get("passes")]
	for passName in passNames:
		# copy values into "_file knobs" (white/multiply/gamma/saturation)
		for knobName in knobNames:
			origKnobName = "{0}_{1}".format(passName, knobName)
			fileKnobName = "{0}_{1}_file".format(passName, knobName)
			try:
				srcKnob = node[origKnobName]
				dstKnob = node[fileKnobName]
			# continue to next knobName if node does not have both the origKnobName and the fileKnobName
			except NameError:
				continue
			copyKnobValues(srcKnob, dstKnob)


def copyKnobValues(srcKnob=None, dstKnob=None):
	""" Copies values from one knob to another

		Keyword Args:
			srcKnob (knob): knob to copy values from
			dstKnob (knob): knob to copy values to
	"""
	if not srcKnob or not dstKnob or srcKnob.Class() != dstKnob.Class():
		return
	dstKnob.fromScript(srcKnob.toScript())


def setToDefault(knob):
	""" Returns a knob to its default value """
	if not knob:
		return
	knob.clearAnimated()
	knob.setValue(_defaultValue(knob))


def _defaultValue(knob):
	""" Determines the default value for given knob

		Returns:
			(float): default value for input knob
	"""
	knobString = knob.name()
	for subString in _settings.LIGHTMIX_DEFAULT_ZERO_KNOB_NAMES:
		if subString in knobString:
			return 0.0
	return 1.0


def setLightMultKnobsToDefault(node):
	""" Sets all knobs on a lightMult node to default

		Args:
			node (nuke.nodes): lightMult node to set values to default
	"""
	if not isLightMult(node):
		return
	for tab in [tab for tab in _settings.LIGHTMIX_TABS if tab.get("name") == "multiLights"]:
		passes = tab.get("passes")
		for passObj in passes:
			for knobSuffix in _settings.LIGHTMULT_LINKED_KNOB_LABELS_ORDERED:
				linkKnobName = "{0}_{1}".format(passObj.get("name"), knobSuffix)
				fileKnobName = "{0}_file".format(linkKnobName)
				for knobName in [linkKnobName, fileKnobName]:
					setToDefault(node[knobName])


def knobIsDefault(knob):
	""" Determines whether given knob is at its default value

		Args:
			knob (knob): the knob to check for default value

		Returns:
			(bool): True if knob is set to its default value, otherwise False
	"""
	defaultValue = _defaultValue(knob)
	knobValue = knob.getValue() if knob.Class() == "Link_Knob" else knob.value()
	#if knob is not the default value, return False
	if knobValue not in [defaultValue, [defaultValue for i in range(4)]]:
		return False
	#otherwise, assume we ARE set to the default!
	return True


def knobComp(knob_a, knob_b):
	""" Determines whether two knobs are identical

		Args:
			knob_a (knob): first knob to compare
			knob_b (knob): second knob to compare

		Returns:
			(bool): True if knobs are identical in value (keyframes and all) otherwise False
	"""
	#not equal if either knob is None or if the classes do not match
	if not knob_a or not knob_b or knob_a.Class() != knob_b.Class():
		return False
	#if toScript values are identical, we match!
	if knob_a.toScript() == knob_b.toScript():
		return True
	#double check that knobs are not both default but "inequal" (as in [1.0] vs. [1.0, 1.0, 1.0, 1.0])
	elif knobIsDefault(knob_a) and knobIsDefault(knob_b):
		return True
	return False


def addInput(node):
	""" adds an input inside lightMix nodes

		Args:
			node (node): lightMix node for which to add an input

		Returns:
			inputNode (node): added Input node
	"""
	with node:
		inputNode = nuke.nodes.Input()
		colorNodes([inputNode])
	return inputNode


def colorChildren(node):
	""" Colors children of a Group node to match globals

		Arguments:
			node (node): node whose children will be coloured
	"""
	if node.Class() == "Group":
		colorNodes(nodes=node.nodes())


def colorNodes(nodes=None):
	""" Colors supplied nodes to match lightMix globals

		Keyword Args nodes (list): nodes to be coloured to match globals
	"""
	if not nodes or not len(nodes):
		return
	for childNode in nodes:
		if not childNode.Class() in ["StickyNote", "BackdropNode"]:
			childNode["tile_color"].setValue(_settings.LIGHTMIX_INTERNAL_TILE_COLOR)
			childNode["note_font_color"].setValue(_settings.LIGHTMIX_INTERNAL_FONT_COLOR)
		elif childNode.Class() == "BackdropNode":
			childNode["tile_color"].setValue(_settings.LIGHTMIX_BACKDROPNODE_TILE_COLOR)


def removeChildNodes(groupNode):
	""" Deletes all child nodes from a Group node

		Args:
			groupNode (nuke.nodes.Group): Group node for which to delete children
	"""
	for childNode in groupNode.nodes():
		nuke.delete(childNode)


def refreshLightMixTable(node=None):
	""" Refreshes the lightmix_table knob for given node

		Keyword Args:
			node (node): the (potential) lightMix node for which to refresh table
	"""
	node = node or nuke.thisNode()
	if not node.shown():
		return
	if isLightMix(node):
		knobName = "lightMix_table"
	elif isLightMult(node):
		knobName = "lightMult_table"
	if not knobName in node.knobs():
		return
	try:
		widget = node[knobName].getObject()
		widget.refreshTablesAndTabColors()
	# ignore case that Qt widget is non-existent (properties never opened) or deleted (properties opened then closed)
	except (AttributeError, RuntimeError):
		pass


def setupLightMixKnobDefaults():
	""" Sets up knob default for our lightMix grading knobs """
	tabs = _settings.LIGHTMIX_TABS + _settings.LIGHTMIX_FUR_TABS
	for passName in [passObj.get("name") for tab in tabs for passObj in tab.get("passes")]:
		# "_group_visible" knobs default to True
		groupVisibleKnobName = "{0}_group_visible".format(passName)
		nuke.knobDefault("Group.{0}".format(groupVisibleKnobName), "True")
		# white/multiply/gamma/saturation knobs default to 1.0, add knob defaults to 0.0
		knobNames = list(_settings.LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME.keys())
		knobNames.extend(list(_settings.LIGHTMULT_LINKED_KNOB_LABEL_TO_NAME.keys()))
		for suffix in knobNames:
			value = "1.0"
			if suffix in _settings.LIGHTMIX_DEFAULT_ZERO_KNOB_NAMES:
				value = "0.0"
			linkKnobName = "{0}_{1}".format(passName, suffix)
			fileKnobName = "{0}_file".format(linkKnobName)
			for knobName in [linkKnobName, fileKnobName]:
				nuke.knobDefault("Group.{0}".format(knobName), value)
				nuke.knobDefault("lightMult.{0}".format(knobName), value)
	nuke.knobDefault("Group.numLights", "{0:.1f}".format(_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS))
	nuke.knobDefault("lightMult.numLights", "{0:.1f}".format(_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS))
	nuke.knobDefault("Multiply.strength", "1.0")


def getAssetURI(node):
	""" Grabs the Tessa asset URI (stored in a "_assetURI" knob) for given node

		Args:
			node (nuke.nodes): node for which to grab asset URI

		Returns:
			(str): string representation of Tessa asset URI (empty string if None)
	"""
	if node.knobs().get("_assetURI"):
		return node["_assetURI"].value()
	return ""
