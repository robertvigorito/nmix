from __future__ import division
from builtins import str
from builtins import range
from past.utils import old_div
import os
import nuke
import nukescripts
import re
from mpc.pyqtUtils import utils as _pyqtUtils
from mpc.nuke.compTools.comp.lightMix import (
	callbacks as _lightMixCallbacks,
	utils as _lightMixUtils,
	_settings,
)
from mpc import logging as _logging
_log = _logging.getLogger()


# global vars defining scale of generated trees
_PIPE_WIDTH = 600
_PORTION_MARGIN = 300
_PORTION_HEIGHT = 2500
# node spacing/screensizes to enable clean formatting of generated trees
_COPY_NODE_SPACING = (0, 10)
_COPY_NODE_SIZE = (80, 56)
_DOT_NODE_SIZE = (12, 12)
_GRADE_NODE_SIZE = (80, 32)
_LABELLED_REMOVE_NODE_SIZE = (80, 44)



def _getLeftoversExpressions(type="lightMix", numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS, multiLightSum=True):
	""" Generates list of leftovers expressions for given number of lights

		Keyword Args:
			type (str): type of node ("lightMix"/"lightMixFur"/"lightMult") for which to create leftovers expressions
			numLights (int): number of lights for which to build expressions
			multilightSum (bool): True if we are adding up multiLights; False if we are adding up diff/spec/misc components

		Returns:
			expressions (list): expression strings to be applied to knobs of an Expression node
	"""
	numLights = min(numLights, _settings.LIGHTMIX_MAX_NUM_LIGHTS)
	expressions = []
	channels = ["red", "green", "blue"]
	if multiLightSum:
		layerPrefixes = ["diffMulti", "specMulti"]
		if type == "lightMixFur":
			layerPrefixes = ["diffMulti", "specDirMulti", "specIndMulti"]
		layerPrefixes = ["{0}{1}".format(prefix, lightNum) for prefix in layerPrefixes for lightNum in range(numLights)]
		for channelName in channels:
			sumList = ["{0}.{1}".format(prefix, channelName) for prefix in layerPrefixes]
			channelExprString = "{0} - ({1} + emission.{2})".format(channelName[0], " + ".join(sumList), channelName)
			expressions.append(channelExprString)
	else:
		# generate an expression for each channel
		for channelName in channels:
			channelExprString = "{0} - (diffDir.{1} + diffInd.{1} + emission.{1} + specDir.{1} + specInd.{1})".format(channelName[0], channelName)
			expressions.append(channelExprString)
	return expressions


def _createLeftoversExpressionNode(type="lightMix", numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS, multiLightSum=True):
	""" Generates expression to calculate "leftovers" for a PRMAN render

		Keyword Args:
			type (str): type of node ("lightMix"/"lightMixFur"/"lightMult") for which to create leftovers expressions
			numLights (int): number of lights for which to build expressions
			multilightSum (bool): True if we are adding up multiLights; False if we are adding up diff/spec/misc components

		Returns:
			expressionNode (nuke.nodes.Expression): a "leftovers" expression node built for the given number of lights
	"""
	expressions = _getLeftoversExpressions(type=type, numLights=numLights, multiLightSum=multiLightSum)
	label = "RGB - (DIFFMULTI + SPECMULTI + EMISSION)"
	if type == "lightMixFur":
		label = "RGB - (DIFFMULTI + SPECDIRMULTI + SPECINDMULTI + EMISSION)"
	if not multiLightSum:
		label = "RGB - (DIFFDIR + DIFFIND + SPECDIR + SPECIND + EMISSION)"
	expressionNode = nuke.nodes.Expression(expr0=expressions[0], expr1=expressions[1], expr2=expressions[2], label=label)
	return expressionNode


def _createDiffuseMultGroup(groupNode=None, numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS, multiplyByDiffCol=True):
	""" Creates a group to house our many expression nodes multiplying diff layers by DIFFCOL and also by DIFFDIR/DIFFIND/SSS grades

		Keyword Args:
			groupNode (node): node to rebuild using given numLights, OR None if a new Group node is to be created
			numLights (int): number of lights for which to build expressions

		Returns:
			groupNode (node): the built (or rebuilt) groupNode
	"""
	if not groupNode:
		label = "DIFF MULTILIGHTS * DIFFCOL * DIFF_GRADES"
		if not multiplyByDiffCol:
			label = "DIFF MULTILIGHTS * DIFF_GRADES"
		groupNode = nuke.nodes.Group(label=label)
	else:
		_lightMixUtils.removeChildNodes(groupNode)
	with groupNode:
		createdNodes = []
		createdNodes.append(_createDiffGradesExpressionNode(multiplyByDiffCol=multiplyByDiffCol))
		diffMultiLightNames = ["diffMulti{0}".format(i) for i in range(numLights)]
		createdNodes.extend(_createDiffMultExpressionNodes(diffMultiLightNames, multiplyByDiffCol=multiplyByDiffCol))
		createdNodes.extend(_createDiffMultExpressionNodes(
			_settings.LIGHTMIX_DIFFCOL_GRADED_MULTIPLIED_LAYERS,
			multiplyByDiffCol=multiplyByDiffCol,
		))
		createdNodes.insert(0, nuke.nodes.Input())
		createdNodes.append(nuke.nodes.Output())
		_connectNodelist(createdNodes)
		for node in createdNodes[1:]:
			node.setYpos(node.input(0).ypos() + _GRADE_NODE_SIZE[1] + 12)
	_lightMixUtils.colorChildren(groupNode)
	return groupNode


def _createSpecDirGradesExpressionNode():
	""" Creates an expression node to divide our graded specular direct layers by their original counterparts

		Returns:
			expressionNode (node): an Expression node that outputs the "spec_grades" layer (graded specs/original specs)
	"""
	label = "SPECDIR_GRADES = GRADED SPECDIR / ORIGINAL SPECDIR"
	expressions, outputChannelNames, tempExprs, tempNames = ([], [], [], [])
	outputLayerName = "specDir_grades"
	for channelName in ["red", "green", "blue"]:
		tempName = "edit_{0}".format(channelName[0])
		tempNames.append(tempName)
		#tempExprs.append("(specDir_graded.{0} + specInd_graded.{0})/(specDir.{0} + specInd.{0})".format(channelName))
		tempExprs.append("(specDir_graded.{0})/(specDir.{0})".format(channelName))
		expressions.append("isnan({0}) || isinf({0}) ? 0 : {0}".format(tempName))
		outputChannelNames.append("{0}.{1}".format(outputLayerName, channelName))
	# add a layer in nuke (in case it is not there already)
	nuke.Layer(outputLayerName, outputChannelNames)
	expresssionNode = nuke.nodes.Expression(
		temp_name0=tempNames[0],
		temp_name1=tempNames[1],
		temp_name2=tempNames[2],
		temp_expr0=tempExprs[0],
		temp_expr1=tempExprs[1],
		temp_expr2=tempExprs[2],
		expr0=expressions[0],
		expr1=expressions[1],
		expr2=expressions[2],
		channel0=outputChannelNames[0],
		channel1=outputChannelNames[1],
		channel2=outputChannelNames[2],
		label=label,
	)
	return expresssionNode


def _createSpecIndGradesExpressionNode():
	""" Creates an expression node to divide our graded specular indirect layers by their original counterparts

		Returns:
			expressionNode (node): an Expression node that outputs the "spec_grades" layer (graded specs/original specs)
	"""
	label = "SPECIND_GRADES = GRADED SPECIND / ORIGINAL SPECIND"
	expressions, outputChannelNames, tempExprs, tempNames = ([], [], [], [])
	outputLayerName = "specInd_grades"
	for channelName in ["red", "green", "blue"]:
		tempName = "edit_{0}".format(channelName[0])
		tempNames.append(tempName)
		tempExprs.append("(specInd_graded.{0})/(specInd.{0}/diffCol.{0})".format(channelName))
		expressions.append("isnan({0}) || isinf({0}) ? 0 : {0}".format(tempName))
		outputChannelNames.append("{0}.{1}".format(outputLayerName, channelName))
	# add a layer in nuke (in case it is not there already)
	nuke.Layer(outputLayerName, outputChannelNames)
	expresssionNode = nuke.nodes.Expression(
		temp_name0=tempNames[0],
		temp_name1=tempNames[1],
		temp_name2=tempNames[2],
		temp_expr0=tempExprs[0],
		temp_expr1=tempExprs[1],
		temp_expr2=tempExprs[2],
		expr0=expressions[0],
		expr1=expressions[1],
		expr2=expressions[2],
		channel0=outputChannelNames[0],
		channel1=outputChannelNames[1],
		channel2=outputChannelNames[2],
		label=label,
	)
	return expresssionNode


def _createSpecularMultGroup(type="lightMix", groupNode=None, numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS):
	""" Creates a group to house our many expression nodes multiplying spec layers by spec_grades

		Keyword Args:
			groupNode (node): node to rebuild using given numLights, OR None if a new Group node is to be created
			numLights (int): number of lights for which to build expressions

		Returns:
			groupNode (node): the built (or rebuilt) groupNode
	"""
	if not groupNode:
		label = "SPEC MULTILIGHTS * SPEC_GRADES"
		if type == "lightMixFur":
			label = "SPEC MULTILIGHTS * DIFFCOL * SPECDIR_GRADES * SPECIND_GRADES"
		groupNode = nuke.nodes.Group(label=label)
	else:
		_lightMixUtils.removeChildNodes(groupNode)
	with groupNode:
		createdNodes = []
		if type != "lightMixFur":
			createdNodes.append(_createSpecGradesExpressionNode())
			layerNames = ["specMulti{0}".format(i) for i in range(numLights)]
			createdNodes.extend(_createSpecMultExpressionNodes(layerNames=layerNames))
		else:
			createdNodes.append(_createDiffGradesExpressionNode(multiplyByDiffCol=False))
			createdNodes.append(_createSpecDirGradesExpressionNode())
			createdNodes.append(_createSpecIndGradesExpressionNode())
			layerNames = ["specDirMulti{0}".format(i) for i in range(numLights)]
			specDirMultExpressionNodes = _createSpecMultExpressionNodes(
				layerNames=layerNames,
				multiplyBySpecDirGrades=True,
				multiplyBySpecGrades=False,
			)
			layerNames = ["specIndMulti{0}".format(i) for i in range(numLights)]
			specIndMultiMultExpressionNodes = _createSpecMultExpressionNodes(
				layerNames=layerNames,
				multiplyByDiffCol=True,
				multiplyBySpecIndGrades=True,
				multiplyBySpecGrades=False,
			)
			specIndComponentMultExpressionNodes = _createSpecMultExpressionNodes(
				layerNames=["specInd_graded"],
				multiplyByDiffCol=True,
				multiplyBySpecGrades=False,
			)
			createdNodes.extend(specDirMultExpressionNodes)
			createdNodes.extend(specIndMultiMultExpressionNodes)
			createdNodes.extend(specIndComponentMultExpressionNodes)
		createdNodes.insert(0, nuke.nodes.Input())
		createdNodes.append(nuke.nodes.Output())
		_connectNodelist(createdNodes)
		for node in createdNodes[1:]:
			node.setYpos(node.input(0).ypos() + _GRADE_NODE_SIZE[1] + 12)
	_lightMixUtils.colorChildren(groupNode)
	return groupNode


def _createTempLayerRemovalGroup(groupNode=None):
	""" Creates (or loads) group node with nodes to remove temporary layers

		Keyword args:
			groupNode (nuke.nodes.*): existing Group node to update
	"""
	if not groupNode:
		groupNode = nuke.nodes.Group(label="COPY & REMOVE \"_GRADED\" LAYERS")
	else:
		_lightMixUtils.removeChildNodes(groupNode)
	with groupNode:
		rgbChannels = ["red", "green", "blue"]
		createdNodes = []
		gradedLayerNames = _settings.LIGHTMIX_DIFFUSE_LAYERS_WITH_GRADED_COUNTERPARTS + _settings.LIGHTMIX_SPECULAR_LAYERS_WITH_GRADED_COUNTERPARTS
		# add "Shuffle" like Expression nodes to copy "_graded" channels over to original counterparts
		for layerName in gradedLayerNames:
			channels = ["{0}.{1}".format(layerName, channel) for channel in rgbChannels]
			nuke.Layer(layerName, channels)
			if layerName == "diffInd":
				expressions = ["{0}_graded.{1} + subsurface_graded.{1}".format(layerName, channel) for channel in rgbChannels]
			else:
				expressions = ["{0}_graded.{1}".format(layerName, channel) for channel in rgbChannels]
			label = "{0}_graded -> {0}".format(layerName)
			gradedToOriginalNode = nuke.nodes.Expression(
				channel0=channels[0],
				channel1=channels[1],
				channel2=channels[2],
				expr0=expressions[0],
				expr1=expressions[1],
				expr2=expressions[2],
				label=label.upper(),
			)
			createdNodes.append(gradedToOriginalNode)
		removeNode1 = nuke.nodes.Remove(
			operation="remove",
			channels="diffCol_graded",
			channels2="diffDir_graded",
			channels3="diffInd_graded",
			channels4="diff_grades",
			label="DROP INTERMEDIATE CHANNELS",
		)
		removeNode2 = nuke.nodes.Remove(
			operation="remove",
			channels="subsurface_graded",
			channels2="specDir_graded",
			channels3="specInd_graded",
			channels4="spec_grades",
			label="DROP INTERMEDIATE CHANNELS",
		)
		removeNode3 = nuke.nodes.Remove(
			operation="remove",
			channels="specDir_grades",
			channels2="specInd_grades",
			label="DROP INTERMEDIATE CHANNELS",
		)
		createdNodes.append(removeNode1)
		createdNodes.append(removeNode2)
		createdNodes.append(removeNode3)
		createdNodes.insert(0, nuke.nodes.Input())
		createdNodes.append(nuke.nodes.Output())
		_connectNodelist(createdNodes)
		# shift final nodes down to compensate for Remove node labels
		for node in createdNodes[1:-3]:
			node.setYpos(node.input(0).ypos() + _GRADE_NODE_SIZE[1] + 12)
		for node in createdNodes[-3:]:
			node.setYpos(node.input(0).ypos() + _LABELLED_REMOVE_NODE_SIZE[1] + 12)
	_lightMixUtils.colorChildren(groupNode)
	return groupNode


def _connectNodelist(nodes, placeNodes=True, spacing=20):
	""" Works up a node list, connecting and placing upstream nodes as we go

		Args:
			nodes (list): list of nodes to connect and/or align

		Keyword Args:
			spacing (int): amount of spacing to place between connected nodes
			placeNodes (bool): whether or not nodes should be placed
	"""
	if not nodes:
		return
	# start at end of node list
	index = len(nodes) - 1
	while index > 0:
		currNode = nodes[index]
		prevNode = nodes[index - 1]
		numInputs = 1
		if currNode.Class() in ["Merge2"]:
			numInputs = 2
		for i in range(numInputs):
			currNode.setInput(i, prevNode)
		if placeNodes:
			prevNode.setXYpos(
				currNode.xpos() + old_div((currNode.screenWidth() - prevNode.screenWidth()),2),
				currNode.ypos() - prevNode.screenHeight() - spacing,
			)
		index -= 1


def _createDiffGradesExpressionNode(multiplyByDiffCol=True):
	""" Creates an expression node to divide our graded DIFFUSE layers by their original counterparts

		Returns:
			expressionNode (node): an Expression node that outputs the "diff_grades" layer (graded diffs/original diffs)
	"""
	channels = ["red", "green", "blue"]
	tempNames = ["edit_{0}".format(channel[0]) for channel in channels]
	tempExprs = ["(diffDir_graded.{0} + diffInd_graded.{0} + subsurface_graded.{0})/((diffDir.{0} + diffInd.{0})/diffCol.{0})".format(channel) for channel in channels]
	if not multiplyByDiffCol:
		tempExprs = ["(diffDir_graded.{0} + diffInd_graded.{0} + subsurface_graded.{0})/(diffDir.{0} + diffInd.{0})".format(channel) for channel in channels]
	exprs = ["isnan({0}) || isinf({0}) ? 0 : {0}".format(name) for name in tempNames]
	label = "DIFF_GRADES = GRADED DIFF / ORIGINAL DIFF"
	outputLayerName = "diff_grades"
	channels = ["{0}.{1}".format(outputLayerName, channel) for channel in channels]
	# add a layer in nuke (in case it is not there already)
	nuke.Layer(outputLayerName, channels)
	expressionNode = nuke.nodes.Expression(
		temp_name0=tempNames[0],
		temp_name1=tempNames[1],
		temp_name2=tempNames[2],
		temp_expr0=tempExprs[0],
		temp_expr1=tempExprs[1],
		temp_expr2=tempExprs[2],
		expr0=exprs[0],
		expr1=exprs[1],
		expr2=exprs[2],
		channel0=channels[0],
		channel1=channels[1],
		channel2=channels[2],
		label=label,
	)
	return expressionNode


def _createSpecGradesExpressionNode():
	""" Creates an expression node to divide our graded SPECULAR layers by their original counterparts

		Returns:
			expressionNode (node): an Expression node that outputs the "spec_grades" layer (graded specs/original specs)
	"""
	label = "SPEC_GRADES = GRADED SPEC / ORIGINAL SPEC"
	expressions, outputChannelNames, tempExprs, tempNames = ([], [], [], [])
	outputLayerName = "spec_grades"
	for channelName in ["red", "green", "blue"]:
		tempName = "edit_{0}".format(channelName[0])
		tempNames.append(tempName)
		tempExprs.append("(specDir_graded.{0} + specInd_graded.{0})/(specDir.{0} + specInd.{0})".format(channelName))
		expressions.append("isnan({0}) || isinf({0}) ? 0 : {0}".format(tempName))
		outputChannelNames.append("{0}.{1}".format(outputLayerName, channelName))
	# add a layer in nuke (in case it is not there already)
	nuke.Layer(outputLayerName, outputChannelNames)
	expresssionNode = nuke.nodes.Expression(
		temp_name0=tempNames[0],
		temp_name1=tempNames[1],
		temp_name2=tempNames[2],
		temp_expr0=tempExprs[0],
		temp_expr1=tempExprs[1],
		temp_expr2=tempExprs[2],
		expr0=expressions[0],
		expr1=expressions[1],
		expr2=expressions[2],
		channel0=outputChannelNames[0],
		channel1=outputChannelNames[1],
		channel2=outputChannelNames[2],
		label=label,
	)
	return expresssionNode


def _createDiffMultExpressionNodes(layerNames, multiplyByDiffCol=True):
	""" Creates a list of Expression nodes to multiply input layer_names by DIFFCOL,DIFF_GRADES layer(s)

		Keyword Args:
			layerNames (list): layerNames to multiply by diffCol,diff_grades layers

		Returns:
			expressionNodes (list): Expression nodes that represent the layerName(s) channels multiplied by diffCol and diff_grades layers
	"""
	expressionNodes = []
	rgbChannels = ["red", "green", "blue"]
	for layerName in layerNames:
		channels, expressions = ([], [])
		if "graded" in layerName:
			if not multiplyByDiffCol:
				continue
			label = "{0} * DIFFCOL_GRADED".format(layerName.upper())
			for channelName in rgbChannels:
				expressions.append("{0}.{1} * diffCol_graded.{1}".format(layerName, channelName))
				channels.append("{0}.{1}".format(layerName, channelName))
		else:
			label = "{0} * DIFFCOL_GRADED * DIFF_GRADES".format(layerName.upper())
			if not multiplyByDiffCol:
				label = "{0} * DIFF_GRADES".format(layerName.upper())
			for channelName in rgbChannels:
				expression = "{0}.{1} * diffCol_graded.{1} * diff_grades.{1}".format(layerName, channelName)
				if not multiplyByDiffCol:
					expression = "{0}.{1} * diff_grades.{1}".format(layerName, channelName)
				expressions.append(expression)
				channels.append("{0}.{1}".format(layerName, channelName))
		nuke.Layer(layerName, channels)
		expressionNode = nuke.nodes.Expression(
			channel0=channels[0],
			channel1=channels[1],
			channel2=channels[2],
			expr0=expressions[0],
			expr1=expressions[1],
			expr2=expressions[2],
			label=label,
		)
		expressionNodes.append(expressionNode)
	return expressionNodes


def _createSpecMultExpressionNodes(layerNames, multiplyBySpecGrades=True, multiplyByDiffCol=False, multiplyByDiffGrades=False, multiplyBySpecDirGrades=False, multiplyBySpecIndGrades=False):
	""" Creates a list of Expression nodes to multiply input layer_names by SPEC_GRADES layer

		Keyword Args:
			layerNames (list): layerNames to multiply by spec_grades layers

		Returns:
			expressionNodes (list): Expression nodes that represent the layerName(s) channels multiplied by spec_grades layer
	"""
	expressionNodes = []
	rgbChannels = ["red", "green", "blue"]
	for layerName in layerNames:
		channels, expressions = ([], [])
		for channelName in rgbChannels:
			channels.append("{0}.{1}".format(layerName, channelName))
			expression = "{0}.{1}".format(layerName, channelName)
			if multiplyByDiffCol:
				expression = "{0} * diffCol_graded.{1}".format(expression, channelName)
			if multiplyByDiffGrades:
				expression = "{0} * diff_grades.{1}".format(expression, channelName)
			if multiplyBySpecDirGrades:
				expression = "{0} * specDir_grades.{1}".format(expression, channelName)
			if multiplyBySpecIndGrades:
				expression = "{0} * specInd_grades.{1}".format(expression, channelName)
			if multiplyBySpecGrades:
				expression = "{0} * spec_grades.{1}".format(expression, channelName)
			expressions.append(expression)
		label = layerName.upper()
		if multiplyByDiffCol:
			label = "{0} * DIFFCOL_GRADED".format(label)
		if multiplyByDiffGrades:
			label = "{0} * DIFF_GRADES".format(label)
		if multiplyBySpecDirGrades:
			label = "{0} * SPECDIR_GRADES".format(label)
		if multiplyBySpecIndGrades:
			label = "{0} * SPECIND_GRADES".format(label)
		if multiplyBySpecGrades:
			label = "{0} * SPEC_GRADES".format(label)
		nuke.Layer(layerName, channels)
		expressionNode = nuke.nodes.Expression(
			channel0=channels[0],
			channel1=channels[1],
			channel2=channels[2],
			expr0=expressions[0],
			expr1=expressions[1],
			expr2=expressions[2],
			label=label,
		)
		expressionNodes.append(expressionNode)
	return expressionNodes


def _createShaderSumGroup(groupNode=None, numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS, multiLightSum=True):
	""" Creates a group to add together the various multilights and emission/leftovers passes

		Keyword Args:
			groupNode (node): node to rebuild for given numLights; build new Group if None
			numLights (int): number of lights to sum up in our Group

		Returns:
			groupNode (node): the built (or rebuilt) Group
	"""
	label = "RGB = EMISSION + MULTILIGHTS + LEFTOVERS"
	if not multiLightSum:
		label = "RGB = COMPONENTS + LEFTOVERS"
	if not groupNode:
		groupNode = nuke.nodes.Group(label=label)
	else:
		for childNode in groupNode.nodes():
			nuke.delete(childNode)
	with groupNode:
		inputNode = nuke.nodes.Input()
		previousNode = nuke.nodes.Shuffle(
			red=0,
			green=0,
			blue=0,
			alpha=0,
			label="RGBA -> 0",
			inputs=[inputNode],
			xpos=inputNode.xpos(),
			ypos=inputNode.ypos() + _GRADE_NODE_SIZE[1] + _COPY_NODE_SPACING[1],
		)
		if multiLightSum:
			layerNames = ["emission"] + ["multi{0}".format(i) for i in range(numLights)]
		else:
			layerNames = ["diffDir", "diffInd", "emission", "specDir", "specInd"]
		layerNames.append("leftovers")
		rgbChannels = ["red", "green", "blue"]
		for layerName in layerNames:
			# call "nuke.Layer" to ensure that a Nuke layer exists, otherwise "Achannels" knob will not set properly
			layerChannels = ["{0}.{1}".format(layerName, channel) for channel in rgbChannels]
			nuke.Layer(layerName, layerChannels)
			previousNode = nuke.nodes.Merge2(
				operation="plus",
				bbox="B",
				label=layerName.upper(),
				Achannels=layerName,
				inputs=[previousNode, previousNode],
				xpos=previousNode.xpos(),
				ypos=previousNode.ypos() + _GRADE_NODE_SIZE[1] + _COPY_NODE_SPACING[1],
			)
		nuke.nodes.Output(
			inputs=[previousNode],
			xpos=previousNode.xpos(),
			ypos=previousNode.ypos() + _GRADE_NODE_SIZE[1] + _COPY_NODE_SPACING[1],
		)
	_lightMixUtils.colorChildren(groupNode)
	return groupNode


def _createDivideByDiffcolExpressionNode():
	""" Create an Expression node that divides RGB by diffCol layer

		Returns:
			expressionNode (node): Expression node that divides RGB by the diffCol layer
	"""
	channels = ["red", "green", "blue"]
	tempNames = ["div_{0}".format(channel[0]) for channel in channels]
	tempExprs = ["{0}/diffCol.{1}".format(channel[0], channel) for channel in channels]
	expressions = ["isnan(div_{0}) || isinf(div_{0})  ? 0 : div_{0}".format(channel[0]) for channel in channels]
	label = "RGB / DIFFCOL"
	expressionNode = nuke.nodes.Expression(
		temp_name0=tempNames[0],
		temp_name1=tempNames[1],
		temp_name2=tempNames[2],
		temp_expr0=tempExprs[0],
		temp_expr1=tempExprs[1],
		temp_expr2=tempExprs[2],
		expr0=expressions[0],
		expr1=expressions[1],
		expr2=expressions[2],
		label=label,
	)
	return expressionNode


def _createDiffindExpressionNode(divideByDiffCol=True):
	""" Create an Expression node that divides RGB by diffCol layer

		Returns:
			expressionNode (node): Expression node that divides the diffInd layer by diffCol layer
	"""
	channels = ["red", "green", "blue"]
	tempNames = ["diffInd_{0}".format(channel[0]) for channel in channels]
	if divideByDiffCol:
		tempExprs = ["({0} - subsurface.{1})/diffCol.{1}".format(channel[0], channel) for channel in channels]
		label = "(RGB - SUBSURFACE) / DIFFCOL"
	else:
		tempExprs = ["{0} - subsurface.{1}".format(channel[0], channel) for channel in channels]
		label = "(RGB - SUBSURFACE)"
	expressions = ["isnan(diffInd_{0}) || isinf(diffInd_{0}) ? 0 : diffInd_{0}".format(channel[0]) for channel in channels]
	expressionNode = nuke.nodes.Expression(
		temp_name0=tempNames[0],
		temp_name1=tempNames[1],
		temp_name2=tempNames[2],
		temp_expr0=tempExprs[0],
		temp_expr1=tempExprs[1],
		temp_expr2=tempExprs[2],
		expr0=expressions[0],
		expr1=expressions[1],
		expr2=expressions[2],
		label=label,
	)
	return expressionNode


def _createMultiLightExpressionNode(layerName=None, type="lightMix"):
	""" Returns a multilight expression node for given layer_name

		Keyword Args:
			layerName (string): layer name for which to build multiLight sum expression node

		Returns:
			expressionNode (node): Expression node that places the sum of diffMulti${LIGHT} + specMulti${LIGHT} into RGB
	"""
	if not layerName or not layerName.startswith("multi"):
		return None
	try:
		multilightNum = int(re.sub("multi", "", layerName))
	except (TypeError, ValueError):
		return None
	channels = ["red", "green", "blue"]
	exprs = ["diffMulti{0}.{1} + specMulti{0}.{1}".format(multilightNum, channel) for channel in channels]
	label = "DIFFMULTI{0} + SPECMULTI{0}".format(multilightNum)
	if type == "lightMixFur":
		exprs = ["diffMulti{0}.{1} + specDirMulti{0}.{1} + specIndMulti{0}.{1}".format(multilightNum, channel) for channel in channels]
		label = "DIFFMULTI{0} + SPECDIRMULTI{0} + SPECINDMULTI{0}".format(multilightNum)
	expressionNode = nuke.nodes.Expression(expr0=exprs[0], expr1=exprs[1], expr2=exprs[2], label=label)
	if type == "lightMult" and layerName.startswith("multi"):
		expressionNode["channel0"].setValue("{0}.red".format(layerName))
		expressionNode["channel1"].setValue("{0}.green".format(layerName))
		expressionNode["channel2"].setValue("{0}.blue".format(layerName))
	return expressionNode


def _getNestedGroup(lightMixNode=None, type="sum"):
	""" Returns nested Group node contained within supplied lightMix

		Keyword Arguments:
			lightMixNode (Node): node to search for leftovers Expression nodes
			type (string): type of Group node to search for ("diffuse", "specular", or "sum")

		returns:
			(Node): Group node contained within given lightMixNode
	"""
	lightMixNode = lightMixNode or nuke.thisGroup()
	if not lightMixNode:
		return None
	labelKey = "rgb"
	if type == "diffuse":
		labelKey = "diff"
	elif type == "specular":
		labelKey = "spec"
	elif type != "sum":
		return None
	groupNodes = [node for node in lightMixNode.nodes() if node.Class() == "Group" and len(node["label"].value().lower().split()) and node["label"].value().lower().split()[0] == labelKey]
	if len(groupNodes) and len(groupNodes) == 1:
		return groupNodes[0]
	return None


def _getLeftoversExpressionNode(lightMixNode=None):
	""" Returns leftovers Expression node contained within supplied lightMix

		Keyword Arguments:
			lightMixNode (Node): node to search for leftovers Expression nodes

		returns:
			(Node): node that contains expressions to generate leftovers
	"""
	lightMixNode = lightMixNode or nuke.thisGroup()
	if not lightMixNode:
		return None
	leftoversExprNode = [childNode for childNode in lightMixNode.nodes() if childNode.Class() == "Expression" and childNode["label"].value().startswith("RGB - ")]
	if len(leftoversExprNode) and len(leftoversExprNode) == 1:
		return leftoversExprNode[0]
	return None


def _createAdjustmentNodes(layerName=None, type="lightMix"):
	""" Creates the adjustment nodes (Multiply/Grade/Saturation/etc.) for given layer/type

		Returns:
			createdNodes (list): list of created nodes
	"""
	stackNodes = []
	# create grade/saturation nodes for lightMix internals
	if type == "lightMix":
		# divide by diffCol after shuffling out diffMultiN layers
		if "diffMulti" in layerName or layerName in ["diffDir", "subsurface"]:
			stackNodes.append(_createDivideByDiffcolExpressionNode())
		elif layerName == "diffInd":
			stackNodes.append(_createDiffindExpressionNode())
		# add our grading/dot/mute nodes
		gradeNode = nuke.nodes.Grade(label=layerName.upper(), black_clamp=False)
		satNode = nuke.nodes.Saturation(label=layerName.upper())
		# link ourselves to top-level knob, if it exists
		for knobLabel, knobName in _settings.LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME.items():
			fullKnobName = "{0}_{1}".format(layerName, knobLabel)
			if nuke.thisGroup().knobs().get(fullKnobName):
				adjustmentNode = gradeNode if knobName != "saturation" else satNode
				nuke.thisGroup().knobs().get(fullKnobName).setLink("{0}.{1}".format(adjustmentNode.name(), knobName))
				adjustmentNode["disable"].setExpression("parent.{0}_cc_disable".format(layerName))
		stackNodes.append(satNode)
		stackNodes.append(gradeNode)
	elif type == "lightMixFur":
		# divide by diffCol after shuffling out diffMultiN layers
		if layerName.startswith("specInd"):
			stackNodes.append(_createDivideByDiffcolExpressionNode())
		elif layerName == "diffInd":
			stackNodes.append(_createDiffindExpressionNode(divideByDiffCol=False))
		# add our grading/dot/mute nodes
		gradeNode = nuke.nodes.Grade(label=layerName.upper(), black_clamp=False)
		satNode = nuke.nodes.Saturation(label=layerName.upper())
		# link ourselves to top-level knob, if it exists
		for knobLabel, knobName in _settings.LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME.items():
			fullKnobName = "{0}_{1}".format(layerName, knobLabel)
			if nuke.thisGroup().knobs().get(fullKnobName):
				adjustmentNode = gradeNode if knobName != "saturation" else satNode
				nuke.thisGroup().knobs().get(fullKnobName).setLink("{0}.{1}".format(adjustmentNode.name(), knobName))
				adjustmentNode["disable"].setExpression("parent.{0}_cc_disable".format(layerName))
		stackNodes.append(satNode)
		stackNodes.append(gradeNode)
	# create multiply/exposure nodes for lightMult internals
	elif type == "lightMult":
		multNode = nuke.nodes.Multiply(label=layerName.upper(), channels="rgb")
		expNode = nuke.nodes.Multiply(label=layerName.upper(), channels="rgb")
		stopsKnob = nuke.Double_Knob("stops")
		stopsKnob.setRange(-5.6833334, 5.6833334)
		# expression value knob so node will multiply appropriately for number of stops
		expNode["value"].setExpression("pow(2, stops)")
		expNode.addKnob(stopsKnob)
		stackNodes.append(multNode)
		stackNodes.append(expNode)
	return stackNodes


def _createAdjustmentNodeStack(layerName=None, inputNode=None, spineNode=None, offsetX=None, offsetY=None, numLights=None, multiLightMode=True, type="lightMix", shuffleCopyOnly=False):
	""" Creates a basic grade/saturation/etc. stack for a given layer_name

		Keyword Args:
			layerName (string): layer for which to build an adjustment stack
			inputNode (string): node to wire into the top of our adjustment stack
			spineNode (string): node we must wire our adjustment stack into to maintain spine
			offsetX (int): amount to offset (in X) our adjustment stack from our inputNode
			offsetY (int): amount to offset (in Y) our adjustment stack from our inputNode
			numLights (int): number of lights to consider when building adjustment stack
			type (str): "lightMix" to create a lightMix stack, "lightMult" to create a lightMult stack
			onlyShuffle (bool): if True, only shuffles and copies in channels, if False, adds adjustmentNodes as well

		Returns:
			createdNodes (list): all nodes created for our adjustment stack (excluding StickyNotes)
	"""
	if not layerName or not inputNode or not spineNode:
		return []
	# force type to lightMult where appropriate
	if nuke.thisNode() and _lightMixUtils.isLightMult(nuke.thisNode()):
		type = "lightMult"
	originalLayerName = layerName
	# scooch mute nodes off to left/right of corresponding Copy node
	muteNodeOffsetX = -40
	if offsetX and offsetX > 0:
		muteNodeOffsetX *= -5
	channels = ["red", "green", "blue"]
	# build a list of our created nodes
	initialDotNode = nuke.nodes.Dot(inputs=[inputNode])
	# shift over top dot if we have an offset
	if offsetX:
		initialDotNode.setXYpos(inputNode.xpos() + offsetX, inputNode.ypos())
	# begin list of all created nodes for this adjustment tree
	createdNodes, stackNodes = [], []
	createdNodes.append(initialDotNode)
	closingDotNode, muteNode = (None, None)
	# create a layer so our Shuffle does not wig out
	nuke.Layer(layerName, ["{0}.{1}".format(layerName, channel) for channel in channels])
	# add "leftovers" Expression node if needed
	if layerName == "leftovers":
		multiLightLeftoversNode = _createLeftoversExpressionNode(type=type, numLights=numLights, multiLightSum=multiLightMode)
		stackNodes.append(multiLightLeftoversNode)
	# otherwise add a simple Shuffle for not multiLight overall grading
	elif not layerName.startswith("multi"):
		shuffleNode = nuke.nodes.Shuffle(label=layerName.upper())
		shuffleNode["in"].setValue(layerName)
		shuffleNode["in2"].setValue("rgba")
		shuffleNode["alpha"].setValue("alpha2")
		stackNodes.append(shuffleNode)
	# otherwise add an Expression to add diffMultiN + specMultiN
	else:
		stackNodes.append(_createMultiLightExpressionNode(layerName, type=type))
	# just add a dot if we are only shuffle/copying
	if shuffleCopyOnly:
		createdNodes.extend(stackNodes)
		closingDotNode = nuke.nodes.Dot()
		createdNodes.append(closingDotNode)
	# otherwise, add the full grading node setup
	else:
		gradingNodes = _createAdjustmentNodes(layerName=layerName, type=type)
		# for lightMults, add a remove node and set our multiply nodes to all channels so that we concatenate
		if type == "lightMult" and layerName.startswith("multi"):
			diffLayerName = "diff{0}".format(layerName.capitalize())
			specLayerName = "spec{0}".format(layerName.capitalize())
			removeNode = nuke.nodes.Remove(
				operation="keep",
				channels=layerName,
				channels2=diffLayerName,
				channels3=specLayerName,
				label="KEEP {0}".format(", ".join([diffLayerName.upper(), specLayerName.upper(), "RGB"]))
			)
			for gradingNode in gradingNodes:
				gradingNode["channels"].setValue("all")
			gradingNodes.insert(0, removeNode)
		stackNodes.extend(gradingNodes)
		createdNodes.extend(stackNodes)
		closingDotNode = nuke.nodes.Dot()
		createdNodes.append(closingDotNode)
		# add a "mute" node
		muteNode = nuke.nodes.Multiply(channels="rgba", value=0, label=layerName.upper())
		muteNode["disable"].setExpression("!parent.{0}_mute".format(layerName))
		createdNodes.append(muteNode)
	# wire up our created nodes thus far
	_connectNodelist(createdNodes, placeNodes=False)
	# certain layers need to be copied back into stream as "${LAYERNAME}_graded" for comparison later - create a new nuke.Layer if needed
	if layerName in _settings.LIGHTMIX_DIFFUSE_LAYERS_WITH_GRADED_COUNTERPARTS + _settings.LIGHTMIX_SPECULAR_LAYERS_WITH_GRADED_COUNTERPARTS:
		layerName += "_graded"
		nuke.Layer(layerName, ["{0}.{1}".format(layerName, channel) for channel in channels])
	# lineup stack nodes
	for i, node in enumerate(stackNodes):
		prevNode = node.input(0)
		xOffset = 0
		yOffset = _GRADE_NODE_SIZE[1] + _COPY_NODE_SPACING[1]
		if i == 0:
			xOffset = old_div((_DOT_NODE_SIZE[0] - _GRADE_NODE_SIZE[0]),2)
			yOffset = _DOT_NODE_SIZE[1] + _COPY_NODE_SPACING[1]
		# add extra offset for vertically long labels
		if prevNode.Class() == "Remove" or "channels" in prevNode.knobs() and prevNode["channels"].value() == "all":
			yOffset += 10
		node.setXYpos(prevNode.xpos() + xOffset, prevNode.ypos() + yOffset)
	froms = ["rgba.{0}".format(channel) for channel in channels]
	tos = ["{0}.{1}".format(layerName, channel) for channel in channels]
	# create a Copy node to copy graded layer back into stream
	copyNode = nuke.nodes.Copy(
		from0=froms[0],
		from1=froms[1],
		from2=froms[2],
		to0=tos[0],
		to1=tos[1],
		to2=tos[2],
		inputs=[spineNode, createdNodes[-1]],
	)
	# wire outputs of spineNode out of copyNode instead
	for node in nuke.thisGroup().nodes():
		if node == spineNode:
			continue
		for inputNum in range(node.inputs()):
			if node.input(inputNum) and node.input(inputNum) == spineNode:
				node.setInput(inputNum, copyNode)
	# set position of Copy node
	copyNodeX = spineNode.xpos()
	if spineNode.Class() == "Dot":
		copyNodeX += old_div((_DOT_NODE_SIZE[0] - _COPY_NODE_SIZE[0]),2)
	if offsetY:
		copyNodeY = stackNodes[-1].ypos() + _GRADE_NODE_SIZE[1] + _COPY_NODE_SPACING[1] + offsetY
	else:
		copyNodeY = spineNode.ypos() + _COPY_NODE_SIZE[1] + _COPY_NODE_SPACING[1]
	copyNode.setXYpos(copyNodeX, copyNodeY)
	copyNodeHeight = _COPY_NODE_SIZE[1]
	muteNodeHeight = _GRADE_NODE_SIZE[1]
	# for lightMult, copy in all channels for "multi" pipes, so that we concatenate properly
	if type == "lightMult" and layerName.startswith("multi"):
		# set muteNode channels to our layerName, as lightMult multi pipes do not copy in RGB
		if muteNode:
			muteNode["channels"].setValue(layerName)
		# add compensation for vertically shorter labels
		copyNodeHeight = 44
		muteNodeHeight = 44
		copyNode["channels"].setValue("all")
		for knobPrefix in ("from", "to"):
			for index in range(3):
				knobName = "{0}{1}".format(knobPrefix, index)
				copyNode[knobName].setValue("none")
	# set position of mute node
	if muteNode:
		muteNode.setXYpos(
			copyNode.xpos() - muteNode.screenWidth() + muteNodeOffsetX,
			copyNode.ypos() + old_div((copyNodeHeight - muteNodeHeight), 2),
		)
		if closingDotNode and closingDotNode.input(0):
			closingDotNode.setXYpos(
				closingDotNode.input(0).xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]), 2),
				muteNode.ypos() + old_div((muteNodeHeight - _DOT_NODE_SIZE[1]), 2),
			)
	elif closingDotNode and closingDotNode.input(0):
		closingDotNode.setXYpos(
			closingDotNode.input(0).xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]), 2),
			copyNode.ypos() + old_div((copyNodeHeight - _DOT_NODE_SIZE[1]), 2),
		)
	stickyNoteNode = nuke.nodes.StickyNote(
		label=originalLayerName,
		note_font_size=50,
		xpos=createdNodes[0].xpos() - 12 * len(originalLayerName),
		ypos=createdNodes[0].ypos() - 100,
	)
	createdNodes.append(stickyNoteNode)
	# add Copy node to our list of created nodes - other functions EXPECT this to be the final node in our createdNodes!
	createdNodes.append(copyNode)
	return createdNodes


def _buildGradingTree(inputNode=None, layerNames=None, numLights=None, type=None, backdropLabel="", shuffleCopyOnly=False):
	""" Builds the grading tree for given layerNames

		Keyword Args:
			inputNode (nuke.nodes.Node): node off of which to build grading tree
			layerNames (list): list of strings of each layerName for which to build grading operations
			numLights (int): number of lights for which to build grading tree
			type (str): either "lightMix" or "lightMult"
			backdropLabel (str): label to place on grading tree's backdrop

		Returns:
			createdNodes (list): list of created nodes
	"""
	createdNodes = []
	spineNode = inputNode
	offsetX = _PIPE_WIDTH if not shuffleCopyOnly else old_div(_PIPE_WIDTH, 2)
	offsetY = _PORTION_HEIGHT if not shuffleCopyOnly else _GRADE_NODE_SIZE[1]
	for i, layerName in enumerate(layerNames):
		stackNodes = _createAdjustmentNodeStack(
			layerName=layerName,
			inputNode=inputNode,
			spineNode=spineNode,
			offsetX=offsetX,
			offsetY=offsetY,
			numLights=numLights,
			type=type,
			shuffleCopyOnly=shuffleCopyOnly,
		)
		createdNodes.extend(stackNodes)
		inputNode = stackNodes[0]
		spineNode = stackNodes[-1]
		if i == 0:
			upperLeftNode = inputNode
			offsetY = None
	if not shuffleCopyOnly:
		backdropNode = nuke.nodes.BackdropNode(
			label=backdropLabel,
			xpos=upperLeftNode.xpos() - 0.5 * _PIPE_WIDTH,
			ypos=upperLeftNode.ypos() + 4 * _GRADE_NODE_SIZE[1] + 10,
			bdwidth=(len(layerNames) + 0.5) * _PIPE_WIDTH,
			bdheight=_PORTION_HEIGHT,
			note_font_size=100,
		)
		createdNodes.insert(0, backdropNode)
	return createdNodes


def _buildLightMixTree(lightMixNode, numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS):
	""" Builds a lightMix tree inside given lightMixNode

		Args:
			lightMixNode (nuke.nodes): container node in which to build lightMix tree
			numLights (int): number of lights for which to build tree
	"""
	type = "lightMix"
	masterInputNode = nuke.nodes.Input()
	unpremultNode = nuke.nodes.Unpremult(
		channels="all",
		xpos=masterInputNode.xpos(),
		ypos=masterInputNode.ypos() + _GRADE_NODE_SIZE[1],
		inputs=[masterInputNode]
	)
	inputNode = nuke.nodes.Dot(
		xpos=unpremultNode.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]), 2),
		ypos=unpremultNode.ypos() + _GRADE_NODE_SIZE[1] + 10,
		inputs=[unpremultNode],
	)
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=_settings.LIGHTMIX_SHADING_LAYERS,
		numLights=numLights,
		type=type,
		backdropLabel="GRADE SHADING\nCOMPONENTS HERE",
	)
	spineNode = gradingTreeNodes[-1]
	# create new input Dot
	inputNode = nuke.nodes.Dot(inputs=[spineNode])
	inputNode.setXYpos(spineNode.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]),2), spineNode.ypos() + _PORTION_MARGIN)
	# create the specMulti grading portion
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=["specMulti{0}".format(i) for i in range(numLights)],
		numLights=numLights,
		type=type,
		backdropLabel="GRADE SPECULAR\nMULTILIGHTS HERE",
	)
	spineNode = gradingTreeNodes[-1]
	# create a stack of nodes to multiply all specMulti* layers by SPEC_GRADES
	specMultGroup = _createSpecularMultGroup(numLights=numLights)
	specMultGroup.setInput(0, spineNode)
	specMultGroup.setXYpos(spineNode.xpos(), spineNode.ypos() + _COPY_NODE_SIZE[1] + _COPY_NODE_SPACING[1])
	# create new input Dot
	inputNode = nuke.nodes.Dot(inputs=[specMultGroup])
	inputNode.setXYpos(specMultGroup.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]),2), specMultGroup.ypos() + _PORTION_MARGIN)
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=["diffMulti{0}".format(i) for i in range(numLights)],
		numLights=numLights,
		type=type,
		backdropLabel="GRADE DIFFUSE\nMULTILIGHTS HERE",
	)
	spineNode = gradingTreeNodes[-1]
	# create a stack of nodes to multiply all diffMulti* layers by DIFFCOL
	diffMultGroup = _createDiffuseMultGroup(numLights=numLights)
	diffMultGroup.setInput(0, spineNode)
	diffMultGroup.setXYpos(spineNode.xpos(), spineNode.ypos() + _COPY_NODE_SIZE[1] + _COPY_NODE_SPACING[1])
	# create new input Dot
	inputNode = nuke.nodes.Dot(
		xpos=diffMultGroup.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]),2),
		ypos=diffMultGroup.ypos() + _PORTION_MARGIN,
		inputs=[diffMultGroup],
	)
	# create the multiLight grading portion
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=["multi{0}".format(i) for i in range(numLights)],
		numLights=numLights,
		type=type,
		backdropLabel="GRADE MULTILIGHTS HERE",
	)
	spineNode = gradingTreeNodes[-1]
	_buildSummationAndOutput(lightMixNode, spineNode, unpremultNode, numLights=numLights, type=type)


def _buildLightMixFurTree(lightMixNode, numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS):
	""" Builds a lightMixFur tree inside given lightMixNode

		Args:
			lightMixNode (nuke.nodes): container node in which to build lightMix tree
			numLights (int): number of lights for which to build tree
	"""
	type = "lightMixFur"
	masterInputNode = nuke.nodes.Input()
	unpremultNode = nuke.nodes.Unpremult(
		channels="all",
		xpos=masterInputNode.xpos(),
		ypos=masterInputNode.ypos() + _GRADE_NODE_SIZE[1],
		inputs=[masterInputNode]
	)
	inputNode = nuke.nodes.Dot(
		xpos=unpremultNode.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]), 2),
		ypos=unpremultNode.ypos() + _GRADE_NODE_SIZE[1] + 10,
		inputs=[unpremultNode],
	)
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=_settings.LIGHTMIX_SHADING_LAYERS,
		numLights=numLights,
		type=type,
		backdropLabel="GRADE SHADING\nCOMPONENTS HERE",
	)
	spineNode = gradingTreeNodes[-1]
	# create new input Dot
	inputNode = nuke.nodes.Dot(inputs=[spineNode])
	inputNode.setXYpos(spineNode.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]),2), spineNode.ypos() + _PORTION_MARGIN)
	# create the specIndMulti grading portion
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=["specIndMulti{0}".format(i) for i in range(numLights)],
		numLights=numLights,
		type=type,
		backdropLabel="GRADE SPECULAR INDIRECT\nMULTILIGHTS HERE",
	)
	spineNode = gradingTreeNodes[-1]
	# create new input Dot
	inputNode = nuke.nodes.Dot(inputs=[spineNode])
	inputNode.setXYpos(spineNode.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]),2), spineNode.ypos() + _PORTION_MARGIN)
	# create the specDirMulti grading portion
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=["specDirMulti{0}".format(i) for i in range(numLights)],
		numLights=numLights,
		type=type,
		backdropLabel="GRADE SPECULAR DIRECT\nMULTILIGHTS HERE",
	)
	spineNode = gradingTreeNodes[-1]
	# create a stack of nodes to multiply all specMulti* layers by SPEC_GRADES AND DIFFCOL, as this is a fur node
	specMultGroup = _createSpecularMultGroup(numLights=numLights, type=type)
	specMultGroup.setInput(0, spineNode)
	specMultGroup.setXYpos(spineNode.xpos(), spineNode.ypos() + _COPY_NODE_SIZE[1] + _COPY_NODE_SPACING[1])
	# create new input Dot
	inputNode = nuke.nodes.Dot(inputs=[specMultGroup])
	inputNode.setXYpos(specMultGroup.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]),2), specMultGroup.ypos() + _PORTION_MARGIN)
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=["diffMulti{0}".format(i) for i in range(numLights)],
		numLights=numLights,
		type=type,
		backdropLabel="GRADE DIFFUSE\nMULTILIGHTS HERE",
	)
	spineNode = gradingTreeNodes[-1]
	# create a stack of nodes to multiply all diffMulti* DIFF_GRADES, but NOT by DIFFCOL, as this is a fur node
	diffMultGroup = _createDiffuseMultGroup(numLights=numLights, multiplyByDiffCol=False)
	diffMultGroup.setInput(0, spineNode)
	diffMultGroup.setXYpos(spineNode.xpos(), spineNode.ypos() + _COPY_NODE_SIZE[1] + _COPY_NODE_SPACING[1])
	# create new input Dot
	inputNode = nuke.nodes.Dot(
		xpos=diffMultGroup.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]),2),
		ypos=diffMultGroup.ypos() + _PORTION_MARGIN,
		inputs=[diffMultGroup],
	)
	# create the multiLight grading portion
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=["multi{0}".format(i) for i in range(numLights)],
		numLights=numLights,
		type=type,
		backdropLabel="GRADE MULTILIGHTS HERE",
	)
	spineNode = gradingTreeNodes[-1]
	_buildSummationAndOutput(lightMixNode, spineNode, unpremultNode, numLights=numLights, type=type)


def _buildLightMultTree(lightMixNode, numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS):
	""" Builds a lightMult tree inside given lightMixNode

		Args:
			lightMixNode (nuke.nodes): container node in which to build lightMult tree
			numLights (int): number of lights for which to build tree
	"""
	type = "lightMult"
	masterInputNode = nuke.nodes.Input()
	unpremultNode = nuke.nodes.Unpremult(
		channels="all",
		xpos=masterInputNode.xpos(),
		ypos=masterInputNode.ypos() + _GRADE_NODE_SIZE[1],
		inputs=[masterInputNode]
	)
	inputNode = nuke.nodes.Dot(
		xpos=unpremultNode.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]), 2),
		ypos=unpremultNode.ypos() + _GRADE_NODE_SIZE[1] + 10,
		inputs=[unpremultNode],
	)
	# create the diffMulti/specMulti/emission shuffling portion
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=["diffMulti{0}".format(i) for i in range(numLights)] + ["specMulti{0}".format(i) for i in range(numLights)] + ["emission"],
		numLights=numLights,
		type=type,
		shuffleCopyOnly=True,
	)
	spineNode = gradingTreeNodes[-1]
	inputNode = nuke.nodes.Dot(
		xpos=spineNode.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]),2),
		ypos=spineNode.ypos() + _PORTION_MARGIN,
		inputs=[spineNode],
	)
	# create the leftovers shuffling portion
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=["leftovers"],
		numLights=numLights,
		type=type,
		shuffleCopyOnly=True,
	)
	prevNode = gradingTreeNodes[-1]
	for strengthLayerName in ["diffMulti{0}".format(i) for i in range(numLights)] + ["specMulti{0}".format(i) for i in range(numLights)]:
		strengthNode = nuke.nodes.Multiply(
			channels=strengthLayerName,
			label=strengthLayerName.upper(),
			xpos=prevNode.xpos(),
			ypos=prevNode.ypos() + _COPY_NODE_SIZE[1] + _COPY_NODE_SPACING[1],
			inputs=[prevNode],
		)
		strengthKnob = nuke.Double_Knob("strength")
		strengthKnob.setValue(1)
		# expression value knob so node will multiply appropriately for number of strength
		strengthNode.addKnob(strengthKnob)
		strengthNode["value"].setExpression("strength")
		prevNode = strengthNode
	inputNode = nuke.nodes.Dot(
		xpos=prevNode.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]),2),
		ypos=prevNode.ypos() + _PORTION_MARGIN,
		inputs=[prevNode],
	)
	# create the multiLight grading portion
	gradingTreeNodes = _buildGradingTree(
		inputNode=inputNode,
		layerNames=["multi{0}".format(i) for i in range(numLights)],
		numLights=numLights,
		type=type,
		backdropLabel="GRADE MULTILIGHTS HERE",
	)
	spineNode = gradingTreeNodes[-1]
	_buildSummationAndOutput(lightMixNode, spineNode, unpremultNode, numLights=numLights, type=type)


def _buildInnerTree(lightMixNode, numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS, type="lightMix"):
	""" Builds the internal tree within provided lightMixNode container with specified number of numLights

		Args:
			lightMixNode (nuke.nodes.Group): Group node container in which to build tree

		Keyword Args:
			numLights (int): number of lights for which to build tree
	"""
	with lightMixNode:
		if type == "lightMix":
			_buildLightMixTree(lightMixNode, numLights=numLights)
		elif type == "lightMixFur":
			_buildLightMixFurTree(lightMixNode, numLights=numLights)
		elif type == "lightMult":
			_buildLightMultTree(lightMixNode, numLights=numLights)
	# color internal nodes
	_lightMixUtils.colorChildren(lightMixNode)
	# add knobs to top level
	_addKnobs(lightMixNode, numLights=numLights, type=type)


def _buildSummationAndOutput(lightMixNode, spineNode, unpremultNode, numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS, type="lightMix"):
	# create a stack of nodes to add up all components of our shader model
	tempLayerRemovalGroup = _createTempLayerRemovalGroup()
	tempLayerRemovalGroup.setInput(0, spineNode)
	tempLayerRemovalGroup.setXYpos(spineNode.xpos(), spineNode.ypos() + _COPY_NODE_SIZE[1] + _COPY_NODE_SPACING[1])
	spineNode = tempLayerRemovalGroup
	shaderSumGroup = _createShaderSumGroup(numLights=numLights)
	shaderSumGroup.setInput(0, spineNode)
	shaderSumGroup.setXYpos(spineNode.xpos(), spineNode.ypos() + _GRADE_NODE_SIZE[1] + _COPY_NODE_SPACING[1])
	spineNode = shaderSumGroup
	# add a Copy node to wire in original alpha
	# use a Shuffle node to ensure that a null input gets a valid alpha (all black, instead of channel error)
	shuffleAlphaNode = nuke.nodes.Shuffle(inputs=[unpremultNode], hide_input=True, label="ENSURE VALID ALPHA")
	copyNode = nuke.nodes.Copy(
		from0="alpha",
		to0="alpha",
		bbox="A",
		xpos=spineNode.xpos(),
		ypos=spineNode.ypos() + _GRADE_NODE_SIZE[1] + _COPY_NODE_SPACING[1],
		inputs=[spineNode, shuffleAlphaNode],
	)
	shuffleAlphaNode.setXYpos(copyNode.xpos() + _COPY_NODE_SIZE[0] + 40, copyNode.ypos())
	# add a Premult to premultiply everything
	premultNode = nuke.nodes.Premult(
		channels="all",
		xpos=copyNode.xpos(),
		ypos=copyNode.ypos() + _GRADE_NODE_SIZE[1] + _COPY_NODE_SPACING[1],
		inputs=[copyNode],
	)
	# add a "solo" node to allow user to quickly view individual layers
	soloNode = _createSoloGroup(type=type)
	soloNode.setInput(0, premultNode)
	soloNode.setXYpos(premultNode.xpos(), premultNode.ypos() + _GRADE_NODE_SIZE[1] + _COPY_NODE_SPACING[1])
	# add an Output node!
	outputNode = lightMixNode.output() or nuke.nodes.Output()
	outputNode.setInput(0, soloNode)
	outputNode.setXYpos(soloNode.xpos(), soloNode.ypos() + _GRADE_NODE_SIZE[1] + _COPY_NODE_SPACING[1])


def _createSoloGroup(groupNode=None, type="lightMix"):
	""" Builds a "solo" Group to enable user to quickly view individual layers

		Keyword Args:
			groupNode (nuke.nodes.Group): optional existing Group to populate with solo logic
			type (str): type of node into which solo Group is being added

		Returns:
			nuke.nodes.Group.  Group node containing solo logic
	"""
	groupNode = groupNode or nuke.nodes.Group(label="SOLO")
	for childNode in groupNode.nodes():
		nuke.delete(childNode)
	with groupNode:
		prevNode = nuke.nodes.Input()
		tabs = _settings.LIGHTMIX_TABS
		if type == "lightMixFur":
			tabs = _settings.LIGHTMIX_FUR_TABS
		if type == "lightMult":
			tabs = _settings.LIGHTMULT_TABS
		layerNames = [passObj.get("name") for tab in tabs for passObj in tab.get("passes")]
		for layerName in layerNames:
			channels = ["{0}.{1}".format(layerName, channel) for channel in ["red", "green", "blue"]]
			# add a layer in nuke (in case it is not there already)
			nuke.Layer(layerName, channels)
			firstDotNode = nuke.nodes.Dot(
				xpos=prevNode.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]), 2),
				ypos=prevNode.ypos() + 60,
				inputs=[prevNode],
			)
			shuffleNode = nuke.nodes.Shuffle(
				out="rgb",
				xpos=firstDotNode.xpos() + 50,
				ypos=firstDotNode.ypos() - old_div((_GRADE_NODE_SIZE[1] - _DOT_NODE_SIZE[1]), 2),
				label=layerName,
				inputs=[firstDotNode],
			)
			shuffleNode["in"].setValue(layerName)
			secondDotNode = nuke.nodes.Dot(
				xpos=shuffleNode.xpos() + old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]), 2),
				ypos=shuffleNode.ypos() + 50,
				inputs=[shuffleNode],
			)
			switchNode = nuke.nodes.Switch(
				xpos=firstDotNode.xpos() - old_div((_GRADE_NODE_SIZE[0] - _DOT_NODE_SIZE[0]), 2),
				ypos=secondDotNode.ypos() - old_div((_GRADE_NODE_SIZE[1] - _DOT_NODE_SIZE[1]), 2),
				which="1",
				label=layerName,
				inputs=[firstDotNode, secondDotNode],
			)
			switchNode["disable"].setExpression("!parent.parent.{0}_solo".format(layerName))
			prevNode = switchNode
		nuke.nodes.Output(xpos=prevNode.xpos(), ypos=prevNode.ypos() + 60, inputs=[prevNode])
	_lightMixUtils.colorChildren(groupNode)
	return groupNode


def _addKnobs(groupNode, numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS, type="lightMix"):
	""" Adds the top-level knobs to our lightMix node

		Args:
			groupNode (node): node to add top-level knobs to

		Keyword Args:
			numLights (int): number of lights for which to add knobs
			type (str): type of node (lightMix/lightMult) for which to add knobs
	"""
	# create lightmix_table knob
	#if type == "lightMix" and "lightMix" not in groupNode.knobs():
	if type.startswith("lightMix") and "lightMix" not in groupNode.knobs():
		groupNode.addKnob(nuke.Tab_Knob("lightMix", type))
		lightMixTableKnob = nuke.PythonCustomKnob("lightMix_table", "", _settings.LIGHTMIX_TABLE_KNOB_PATH)
		groupNode.addKnob(lightMixTableKnob)
	elif type == "lightMult":
		if "lightMult" not in groupNode.knobs():
			groupNode.addKnob(nuke.Tab_Knob("lightMult", "lightMult"))
			lightMixTableKnob = nuke.PythonCustomKnob("lightMult_table", "", _settings.LIGHTMIX_TABLE_KNOB_PATH)
			groupNode.addKnob(lightMixTableKnob)
		if "numLights" not in groupNode.knobs():
			numLightsKnob = nuke.Int_Knob("numLights")
			numLightsKnob.setValue(numLights)
			numLightsKnob.setFlag(nuke.INVISIBLE)
			groupNode.addKnob(numLightsKnob)
	# create _assetURI knob to store path to published lightMix assets
	if "_assetURI" not in groupNode.knobs():
		assetPathKnob = nuke.String_Knob("_assetURI")
		assetPathKnob.setValue("")
		assetPathKnob.setFlag(nuke.INVISIBLE)
		groupNode.addKnob(assetPathKnob)
	nodeTabs = _settings.LIGHTMIX_TABS
	if type == "lightMixFur":
		nodeTabs = _settings.LIGHTMIX_FUR_TABS
	elif type == "lightMult":
		nodeTabs = _settings.LIGHTMULT_TABS
	# iterate through tabs (multiLights/diffuse/specular/etc.)
	for i, tab in enumerate(nodeTabs):
		# create our various grading knobs
		for j, passObj in enumerate(tab.get("passes")):
			passName = passObj["name"]
			groupBeginName = "{0}_group_begin".format(passName)
			groupVisibleName = "{0}_group_visible".format(passName)
			passGroupLabel = passObj["label"]
			# create a group begin (Tab_Knob) to house our grading operations
			if not groupNode.knobs().get(groupBeginName):
				beginTab = nuke.Tab_Knob(groupBeginName, passGroupLabel, nuke.TABBEGINGROUP)
				beginTab.setFlag(nuke.ENDLINE)
				groupNode.addKnob(beginTab)
			# create a group_visible knob to record whether user wishes to display knobs
			if not groupNode.knobs().get(groupVisibleName):
				visibleKnob = nuke.Boolean_Knob(groupVisibleName, "")
				visibleKnob.setFlag(nuke.INVISIBLE)
				visibleKnob.setValue(True)
				groupNode.addKnob(visibleKnob)
			spineNodes, muteNodes = ([], [])
			muteNode = None
			if groupNode.output():
				spineNode = groupNode.output()
				while spineNode:
					spineNodes.append(spineNode)
					spineNode = spineNode.input(0)
				spineCopyNodes = [node for node in spineNodes if node.Class() == "Copy"]
				muteNodes = [node.input(1) for node in spineCopyNodes if node.input(1) and node.input(1).Class() == "Multiply"]
				muteNode = [node for node in muteNodes if node["label"].value() == passName.upper()]
				muteNode = muteNode[0] if len(muteNode) else None
			# get set of grade/sat/mult nodes to possibly set links/expression to later
			labelMatchNodes = [n for n in groupNode.nodes() if n["label"].value() == passName.upper()]
			gradeNode = [n for n in labelMatchNodes if n.Class() == "Grade"]
			satNode = [n for n in labelMatchNodes if n.Class() == "Saturation"]
			matchingMultiplyNodes = [n for n in groupNode.nodes() if n.Class() == "Multiply" and n["label"].value().endswith(passName.upper()) and n not in muteNodes]
			diffMultiplyNodes = [n for n in matchingMultiplyNodes if "diff" in n["label"].value().lower()]
			specMultiplyNodes = [n for n in matchingMultiplyNodes if "spec" in n["label"].value().lower()]
			nonDiffSpecMultiplyNodes = list(set(matchingMultiplyNodes) - set(diffMultiplyNodes) - set(specMultiplyNodes))
			colorNode = [n for n in nonDiffSpecMultiplyNodes if "stops" not in n.knobs()]
			expNode = [n for n in nonDiffSpecMultiplyNodes if "stops" in n.knobs()]
			gradeNode = gradeNode[0] if len(gradeNode) else None
			satNode = satNode[0] if len(satNode) else None
			colorNode = colorNode[0] if len(colorNode) else None
			expNode = expNode[0] if len(expNode) else None
			diffStrengthNode = diffMultiplyNodes[0] if len(diffMultiplyNodes) else None
			specStrengthNode = specMultiplyNodes[0] if len(specMultiplyNodes) else None
			if type.startswith("lightMix"):
				orderedKnobLabels = _settings.LIGHTMIX_LINKED_KNOB_LABELS_ORDERED
				knobLabelToNameDict = _settings.LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME
				knobLabelToLinkedNodeDict = {
					"gain": gradeNode,
					"multiply": gradeNode,
					"offset": gradeNode,
					"gamma": gradeNode,
					"saturation": satNode,
				}
			elif type == "lightMult":
				orderedKnobLabels = _settings.LIGHTMULT_LINKED_KNOB_LABELS_ORDERED
				knobLabelToNameDict = _settings.LIGHTMULT_LINKED_KNOB_LABEL_TO_NAME
				knobLabelToLinkedNodeDict = {
					"color": colorNode,
					"exposure": expNode,
					"diffuse": diffStrengthNode,
					"specular": specStrengthNode,
				}
			for knobLabel in orderedKnobLabels:
				knobName = knobLabelToNameDict.get(knobLabel)
				linkKnobName = "{0}_{1}".format(passName, knobLabel)
				storedFileKnobName = "{0}_file".format(linkKnobName)
				# add a linkKnob to connect to our internal grade/sat node knobs
				if linkKnobName not in groupNode.knobs():
					fileLinkKnob = nuke.PyCustom_Knob("{0}_file_link".format(linkKnobName), "", _settings.LIGHTMIX_FILELINK_KNOB_PATH)
					fileLinkKnob.setFlag(nuke.STARTLINE)
					fileLinkKnob.clearFlag(nuke.ENDLINE)
					groupNode.addKnob(fileLinkKnob)
					linkKnob = nuke.Link_Knob(linkKnobName, knobLabel)
					linkKnob.clearFlag(nuke.STARTLINE)
					# set link if the internal node exists
					linkedNode = knobLabelToLinkedNodeDict.get(knobLabel)
					if linkedNode:
						linkKnob.setLink("{0}.{1}".format(linkedNode.name(), knobName))
					groupNode.addKnob(linkKnob)
				# add an "_file" knob to track the values as stored in the published file (nukeScript)
				if storedFileKnobName not in groupNode.knobs():
					storedFileKnobClass = _settings.LIGHTMIX_KNOB_LABEL_TO_KNOB_CLASS.get(knobLabel) or "AColor_Knob"
					storedFileKnobString = "nuke.{0}(\"{1}\", \"{1}\")".format(storedFileKnobClass, storedFileKnobName)
					storedFileKnob = eval(storedFileKnobString)
					storedFileKnob.setFlag(nuke.INVISIBLE)
					#storedFileKnob.setValue(groupNode[linkKnobName].value())
					groupNode.addKnob(storedFileKnob)
			# add cc_disable knob to turn off all linked grading
			disableCCKnobName = "{0}_cc_disable".format(passName)
			if disableCCKnobName not in groupNode.knobs():
				disableKnob = nuke.Boolean_Knob(disableCCKnobName, "disable cc")
				disableKnob.setFlag(nuke.STARTLINE)
				disableKnob.setTooltip("tick to disable the above grading changes for this component.")
				groupNode.addKnob(disableKnob)
			# expression the "disable" knob of grade/sat node to the cc_disable knob
			for node in list(knobLabelToLinkedNodeDict.values()):
				if node:
					node["disable"].setExpression("parent.{0}".format(disableCCKnobName))
			# add solo knob for our layer
			soloKnobName = "{0}_solo".format(passName)
			if soloKnobName not in groupNode.knobs():
				soloKnob = nuke.Boolean_Knob(soloKnobName, "solo")
				soloKnob.setTooltip("tick to view ONLY the above component.\n\nno need to turn off other 'solo' knobs (system ensures only one 'solo' is turned on at a time).")
				groupNode.addKnob(soloKnob)
			# add mute knob for our layer
			muteKnobName = "{0}_mute".format(passName)
			if muteKnobName not in groupNode.knobs():
				muteKnob = nuke.Boolean_Knob(muteKnobName, "mute")
				muteKnob.setTooltip("tick to ignore the above component's contribution to output.\n\nhas the effect of multiplying component by zero.")
				muteKnob.setFlag(nuke.ENDLINE)
				groupNode.addKnob(muteKnob)
			# expression our multNode disable knob to parent knob
			if muteNode:
				muteNode["disable"].setExpression("!parent.{0}".format(muteKnobName))
			# add divider between linked grading knobs and disable/solo/mute knobs
			dividerKnobName = "{0}_div1".format(passName)
			if dividerKnobName not in groupNode.knobs():
				groupNode.addKnob(nuke.Text_Knob(dividerKnobName, ""))
			# add a Tab_Knob to close group
			groupEndKnobName = "{0}_group_end".format(passName)
			if groupEndKnobName not in groupNode.knobs():
				endTab = nuke.Tab_Knob(groupEndKnobName, "", nuke.TABENDGROUP)
				endTab.setFlag(nuke.STARTLINE)
				groupNode.addKnob(endTab)


def _expandLightMix(groupNode):
	""" Expands provided lightMix node (removing expressions to disable knobs, deleting solo node)

		Args:
			groupNode (node): the (potential) lightMix node to be expanded
	"""
	if not _lightMixUtils.isLightMix(groupNode):
		return
	# grab any grade/mult/sat expression nodes that have expressioned disable knobs
	expressionedNodes = [node for node in groupNode.nodes() if node.Class() in ["Grade", "Multiply", "Saturation"] and node["disable"].hasExpression()]
	# un-expression the disable knobs for our grading/mute nodes
	tabs = _settings.LIGHTMIX_TABS
	if _lightMixUtils.isLightMixFur(groupNode):
		tabs = _settings.LIGHTMIX_FUR_TABS
	for passName in [passObj.get("name") for tab in tabs for passObj in tab.get("passes")]:
		for labelMatchExpressionedNode in [node for node in expressionedNodes if node["label"].value() == passName.upper()]:
			disableValue = labelMatchExpressionedNode["disable"].value()
			labelMatchExpressionedNode["disable"].setExpression("")
			labelMatchExpressionedNode["disable"].clearAnimated()
			labelMatchExpressionedNode["disable"].setValue(disableValue)
	# delete the SOLO node, if we can find it
	outputNode = groupNode.output()
	if outputNode and outputNode.input(0) and outputNode.input(0).Class() == "Group" and outputNode.input(0)["label"].value().startswith("SOLO"):
		nuke.delete(outputNode.input(0))
	# NOW expand using nuke-standard "expand" function
	groupNode.expand()


def _getHighestInOutNodes(lightMixNode):
	""" Gets dictionary of in/out node points for highest multiLight number of given lightMixNode

		Args:
			lightMixNode (nuke.nodes.*): lightMixNode for which to deteremine in/out points

		Returns:
			(dict): of form: {"numLights": current num lights in node, "nodes": {"knobPrefix": [inNode, outNode]}}
	"""
	# validate group node and number of lights
	if not _lightMixUtils.isLightMix(lightMixNode):
		return None
	labelPrefixToKnobPrefix = {
		"DIFFMULTI": "diffMulti",
		"SPECMULTI": "specMulti",
		"SPECDIRMULTI": "specDirMulti",
		"SPECINDMULTI": "specIndMulti",
		"MULTI": "multi",
	}
	# list of label names to look for, based on our node type
	labelPrefixes = ["DIFFMULTI", "SPECMULTI", "MULTI"]
	if _lightMixUtils.isLightMixFur(lightMixNode):
		labelPrefixes = ["DIFFMULTI", "SPECDIRMULTI", "SPECINDMULTI", "MULTI"]
	# get "in" Shuffle/Expression node labels mapped to nodes themselves
	inNodesByLabel = {}
	for node in lightMixNode.nodes():
		if node.Class() == "Shuffle":
			inNodesByLabel[node["label"].value()] = node
		elif node.Class() == "Expression":
			multiLabel = node["label"].value().replace("DIFF", "").split()[0]
			if not multiLabel.startswith("MULTI"):
				continue
			inNodesByLabel[multiLabel] = node
	# determine the highest multiLight number across each of our labelPrefixes
	highestLightNumber = None
	for labelPrefix in labelPrefixes:
		currentHighestLightNumber = None
		for nodeLabel in list(inNodesByLabel.keys()):
			if not nodeLabel.startswith(labelPrefix):
				continue
			try:
				lightNumber = int(nodeLabel.replace(labelPrefix, ""))
			except ValueError:
				continue
			if currentHighestLightNumber is None or lightNumber > currentHighestLightNumber:
				currentHighestLightNumber = lightNumber
		# if we did not locate a highest multi light number for this prefix, log an error and return
		if currentHighestLightNumber is None:
			_log.error("Unable to add lights to node: {0} - could not find highest number {1} node.".format(
				lightMixNode.name(),
				labelPrefix)
			)
			return None
		# if this is our first labelPrefix, set our highestLightNumber
		if highestLightNumber is None:
			highestLightNumber = currentHighestLightNumber
		# if highest light number for current labelPrefix does not match global highest light number, we have a mismatch
		if currentHighestLightNumber != highestLightNumber:
			_log.error("Unable to add lights to node: {0} - highest multiLight number inconsistent across {1} nodes.".format(
				lightMixNode.name(),
				os.sep.join(labelPrefixes))
			)
			return None
	# if we did not locate a single, highest multiLight number for all label prefixes, log an error, return
	if highestLightNumber is None:
		_log.error("Unable to add lights to node: {0} - could not find determine multiLight.".format(lightMixNode.name()))
		return None
	# get the "in" nodes for each of our labelPrefixes, at our highest light number
	inOutNodesByLayerUpper = {}
	for labelPrefix in labelPrefixes:
		label = "{0}{1}".format(labelPrefix, highestLightNumber)
		inNode = inNodesByLabel.get(label)
		if not inNode:
			_log.error("Unable to add lights to node: {0} - could not find {1} node.".format(lightMixNode.name(), label))
			return None
		knobPrefix = labelPrefixToKnobPrefix.get(labelPrefix)
		inOutNodesByLayerUpper[knobPrefix] = [inNode]

	# get the "out" nodes for each of our labelPrefixes, at our highest light number
	copyNodeIter = lightMixNode.output()
	while copyNodeIter:
		if copyNodeIter.Class() != "Copy":
			copyNodeIter = copyNodeIter.input(0)
			continue
		layerNameUpper = copyNodeIter["to0"].value().split(".")[0].upper()
		multiLightNumber = re.sub("[^0-9]", "", layerNameUpper)
		if multiLightNumber != str(highestLightNumber):
			copyNodeIter = copyNodeIter.input(0)
			continue
		layerNamePrefix = re.sub("[0-9]", "", layerNameUpper)
		knobPrefix = labelPrefixToKnobPrefix.get(layerNamePrefix)
		if knobPrefix in inOutNodesByLayerUpper:
			if len(inOutNodesByLayerUpper[knobPrefix]) != 1:
				_log.error("Unable to add lights to node: {0} - too many spine Copy nodes for: {1}.".format(
					lightMixNode.name(),
					knobPrefix)
				)
				return None
			inOutNodesByLayerUpper[knobPrefix].append(copyNodeIter)
		copyNodeIter = copyNodeIter.input(0)
	# ensure that we have an in node and an out node for each layerPrefix
	for labelPrefix in labelPrefixes:
		knobPrefix = labelPrefixToKnobPrefix.get(labelPrefix)
		nodeList = inOutNodesByLayerUpper.get(knobPrefix)
		if not all([isinstance(nodeList, list), len(nodeList) == 2]):
			_log.error("Unable to add lights to node: {0} - unable to locate input Shuffle and output Copy nodes for: {1}.".format(
				lightMixNode.name(),
				knobPrefix)
			)
			return None
	return {"numLights": highestLightNumber + 1, "nodes": inOutNodesByLayerUpper}


def addLights(lightMixNode, numLights=None, showWaitCursor=True):
	""" Adds node structure for specified number of lights to the inside of our lightMix node
		(This is a wrapper to allow testing of the core logic without showing the wait cursor)

		Args:
			lightMixNode (nuke.nodes.*): Group to add numLights to

		Keyword Args:
			numLights (int): number of lights to add

		Returns (bool): True if successful addition of lights; False otherwise
	"""
	addLightsFunc = _addLightsWaitCursor if showWaitCursor else _addLights
	return addLightsFunc(lightMixNode, numLights=numLights)


@_pyqtUtils.showWaitCursor
def _addLightsWaitCursor(lightMixNode, numLights=None):
	""" Adds node structure for specified number of lights to the inside of our lightMix node
		(This is a wrapper to show the wait cursor while adding lights)

		Args:
			lightMixNode (nuke.nodes.*): Group to add numLights to

		Keyword Args:
			numLights (int): number of lights to add

		Returns (bool): True if successful addition of lights; False otherwise
	"""
	return _addLights(lightMixNode, numLights=numLights)


def _addLights(lightMixNode, numLights=None):
	""" Adds node structure for specified number of lights to the inside of our lightMix node

		Args:
			lightMixNode (nuke.nodes.*): Group to add numLights to

		Keyword Args:
			numLights (int): number of lights to add

		Returns (bool): True if successful addition of lights; False otherwise
	"""
	addLightsDict = _getHighestInOutNodes(lightMixNode)
	if not all([isinstance(addLightsDict, dict), addLightsDict.get("numLights") is not None, isinstance(addLightsDict.get("nodes"), dict)]):
		return
	# grab our diff/spec/sum Groups and leftovers Expression nodes, bail if we cannot find all
	diffGroup = _getNestedGroup(lightMixNode=lightMixNode, type="diffuse")
	specGroup = _getNestedGroup(lightMixNode=lightMixNode, type="specular")
	sumGroup = _getNestedGroup(lightMixNode=lightMixNode)
	leftoversExprNode = _getLeftoversExpressionNode(lightMixNode=lightMixNode)
	if not all([diffGroup, specGroup, sumGroup, leftoversExprNode]):
		nuke.error("Unable to locate condensed diff/spec/multi group nodes within {0}.\n\nPlease double-check node labels and retry.".format(lightMixNode.name()))
		return False
	# determine total number of lights we will have when done
	currentNumLights = addLightsDict["numLights"]
	totalNumLights = min(currentNumLights + numLights, _settings.LIGHTMIX_MAX_NUM_LIGHTS)
	# load our diff/spec Groups with the correct setup for our new totalNumLights
	nodeType = _lightMixUtils.getNodeType(lightMixNode)
	_createDiffuseMultGroup(groupNode=diffGroup, numLights=totalNumLights, multiplyByDiffCol=nodeType != "lightMixFur")
	_createSpecularMultGroup(groupNode=specGroup, numLights=totalNumLights, type=_lightMixUtils.getNodeType(lightMixNode))
	# load our sum Group and leftovers Expression nodes if we are in multiLight mode
	if isMultiLightMode(lightMixNode):
		_createShaderSumGroup(groupNode=sumGroup, numLights=totalNumLights)
		# update our leftover expressions to reflect the new totalNumLights
		leftoversExprs = _getLeftoversExpressions(numLights=totalNumLights)
		for i, expr in enumerate(leftoversExprs):
			leftoversExprNode["expr{0}".format(i)].setValue(expr)
	# iterate through layerPrefixes, creating new adjustment stacks for each light between our current and desired
	createdNodes = []
	with lightMixNode:
		treePaddingY = 30
		for layerPrefix, nodeList in addLightsDict["nodes"].items():
			inputNode = nodeList[0]
			if inputNode.input(0) and inputNode.input(0).Class() == "Dot":
				inputNode = inputNode.input(0)
			spineNode = nodeList[1]
			# schooch any "uphill" (higher on nodegraph) nodes up even more to accommodate our new nodes
			uphillNodes = [node for node in lightMixNode.nodes() if node.ypos() <= spineNode.ypos() + treePaddingY]
			for node in uphillNodes:
				node.setYpos(node.ypos() - numLights * (_COPY_NODE_SIZE[1] + _COPY_NODE_SPACING[1]))
			# iterate through each new added light number, adding an adjustment stack
			for i in range(currentNumLights, currentNumLights + numLights):
				layerName = "{0}{1}".format(layerPrefix, i)
				stackNodes = _createAdjustmentNodeStack(
					type=nodeType,
					layerName=layerName,
					inputNode=inputNode,
					spineNode=spineNode,
					offsetX=_PIPE_WIDTH,
				)
				createdNodes.extend(stackNodes)
				inputNode = stackNodes[0]
				spineNode = stackNodes[-1]
	# locate our backdrop nodes
	backdropNodes = [childNode for childNode in lightMixNode.nodes() if childNode.Class() == "BackdropNode"]
	multiBackdrops = [node for node in backdropNodes if "multilight" in node["label"].value().lower()]
	diffBackdrops = [node for node in multiBackdrops if "diffuse" in node["label"].value().lower()]
	specBackdrops = [node for node in multiBackdrops if "specular" in node["label"].value().lower()]
	specDirBackdrops = [node for node in multiBackdrops if "specular direct" in node["label"].value().lower()]
	specIndBackdrops = [node for node in multiBackdrops if "specular indirect" in node["label"].value().lower()]
	multiBackdrops = list(set(multiBackdrops) - set(diffBackdrops + specBackdrops + specDirBackdrops + specIndBackdrops))
	specBackdrops = list(set(specBackdrops) - set(specDirBackdrops + specIndBackdrops))
	diffBackdrop = diffBackdrops[0] if len(diffBackdrops) else None
	specBackdrop = specBackdrops[0] if len(specBackdrops) else None
	specDirBackdrop = specDirBackdrops[0] if len(specDirBackdrops) else None
	specIndBackdrop = specIndBackdrops[0] if len(specIndBackdrops) else None
	multiBackdrop = multiBackdrops[0] if len(multiBackdrops) else None
	# update the backdrop with if node found
	for backdrop in (diffBackdrop, specBackdrop, specDirBackdrop, specIndBackdrop, multiBackdrop, ):
		if backdrop:
			backdrop["bdwidth"].setValue((totalNumLights + 0.5) * _PIPE_WIDTH)
	# update color of new nodes to reflect our scheme
	_lightMixUtils.colorNodes(nodes=createdNodes)
	# update color of child nodes within updated groups
	for lightMixNode in (diffGroup, specGroup, sumGroup):
		_lightMixUtils.colorChildren(lightMixNode)
	return True


def isMultiLightMode(lightMixNode=None):
	""" Determines whether supplied lightMixNode is in multiLight mode or not

		Keyword Arguments:
			lightMixNode (Node): node for which to determine multiLight mode

		Returns:
			(bool): True if in multiLight mode, false otherwise
	"""
	lightMixNode = lightMixNode or nuke.thisGroup()
	if not lightMixNode:
		return None
	leftoversExprNode = _getLeftoversExpressionNode(lightMixNode=lightMixNode)
	sumGroup = _getNestedGroup(lightMixNode=lightMixNode)
	if not leftoversExprNode or not sumGroup:
		return None
	leftoversMultiMode = True
	for i in range(3):
		exprValue = leftoversExprNode["expr{0}".format(i)].value()
		if not "multi" in exprValue.lower():
			leftoversMultiMode = False
			break
	sumMultiMode = False
	for node in sumGroup.nodes():
		if node["label"].value() and "multi" in node["label"].value().lower():
			sumMultiMode = True
			break
	if leftoversMultiMode != sumMultiMode:
		return None
	return sumMultiMode


def setShadingMode(lightMixNode=None, multiLightMode=True):
	""" Puts the supplied lightMixNode into multiLightMode

		Keyword Arguments:
			lightMixNode (Node): node for which to determine multiLight mode
			multiLightMode (bool): whether to place the node into multiLightMode or componentMode

		Returns:
			(bool): True if successful, False otherwise
	"""
	lightMixNode = lightMixNode or nuke.thisGroup()
	if not lightMixNode or not _lightMixUtils.isLightMix(lightMixNode):
		return False
	type = "lightMix"
	if _lightMixUtils.isLightMixFur(lightMixNode):
		type = "lightMixFur"
	# ignore attempts to set ourselves to our already-set mode
	if multiLightMode and isMultiLightMode(lightMixNode) or (not multiLightMode and not isMultiLightMode(lightMixNode)):
		return False
	mode = "components" if isMultiLightMode(lightMixNode) else "multiLights"
	# grab the nodes we need to adjust
	leftoversExprNode = _getLeftoversExpressionNode(lightMixNode=lightMixNode)
	sumGroup = _getNestedGroup(lightMixNode=lightMixNode)
	# bail if we do not have everything we need
	if not leftoversExprNode or not sumGroup:
		return False
	_lightMixCallbacks.removeCallbacks()
	# start a fresh undo stack
	nuke.Undo.begin()
	nuke.Undo.name("set {0} shading model to {1}".format(lightMixNode.name(), mode))
	# store selected nodes so that we can restore selection state later
	selectedNodes = [node for node in lightMixNode.nodes() if node.isSelected()]
	for node in selectedNodes:
		node.setSelected(False)
	with lightMixNode:
		# will will delete our sum and leftovers nodes, so remove them from selection list
		for node in [leftoversExprNode, sumGroup] + sumGroup.nodes():
			try:
				selectedNodes.remove(node)
			except ValueError:
				continue
		# build a new "leftovers" Expression node, replace our current "leftovers" node with it
		leftoversExprNode.setSelected(True)
		numLights = _lightMixUtils.numNodeLights(lightMixNode=lightMixNode)
		newLeftoversExprNode = _createLeftoversExpressionNode(type=type, numLights=numLights, multiLightSum=multiLightMode)
		newLeftoversExprNode.setXYpos(leftoversExprNode.xpos(), leftoversExprNode.ypos())
		newLeftoversExprNode.setInput(0, leftoversExprNode.input(0))
		for node in lightMixNode.nodes():
			for inputNum in range(node.inputs()):
				if node.input(inputNum) and node.input(inputNum) == leftoversExprNode:
					node.setInput(inputNum, newLeftoversExprNode)
		nuke.delete(leftoversExprNode)
		newLeftoversExprNode.setSelected(False)
		# build a new "sum" Group node, replace our current "sum" node with it
		sumGroup.setSelected(True)
		newSumGroup = _createShaderSumGroup(numLights=numLights, multiLightSum=multiLightMode)
		newSumGroup.setXYpos(sumGroup.xpos(), sumGroup.ypos())
		newSumGroup.setInput(0, sumGroup.input(0))
		for node in lightMixNode.nodes():
			for inputNum in range(node.inputs()):
				if node.input(inputNum) and node.input(inputNum) == sumGroup:
					node.setInput(inputNum, newSumGroup)
		nuke.delete(sumGroup)
		# ensure that colors are consistent for newly created nodes
		_lightMixUtils.colorNodes([newLeftoversExprNode, newSumGroup])
		_lightMixUtils.colorChildren(newSumGroup)
	# restore selection state
	for node in selectedNodes:
		node.setSelected(True)
	nuke.Undo.end()
	_lightMixCallbacks.addCallbacks()
	return True


def expandNodes(nodes=None):
	""" Expands all node in provided list, expanding lightMix with special considerations, standard Groups per usual

		Keyword Args:
			nodes (list): nodes to be expanded
	"""
	if not nodes:
		return
	# get list of ALL group nodes
	groupNodes = [node for node in nodes if node.Class() in ("Group", "LiveGroup")]
	# get list of lightMix nodes
	lightMixNodes = [node for node in groupNodes if _lightMixUtils.isLightMix(node)]
	# get list of standard group nodes
	standardGroupNodes = list(set(groupNodes) - set(lightMixNodes))
	nuke.Undo.begin()
	nuke.Undo.name("expand lightMix node(s)")
	if len(lightMixNodes):
		_lightMixCallbacks.removeCallbacks()
		for node in lightMixNodes:
			_expandLightMix(node)
		_lightMixCallbacks.addCallbacks()
	for node in standardGroupNodes:
		node.expand()
	nuke.Undo.end()


def createExpressionedChild(node=None, xpos=None, ypos=None):
	""" Builds a child node with knob values expressioned to our own

		Keyword Args:
			node (nuke.nodes): a node (lightMix or lightMult) for which to create a child

		Returns:
			childNode (nuke.nodes): the resulting child node
	"""
	node = node or nuke.thisNode()
	if not (_lightMixUtils.isLightMix(node) or _lightMixUtils.isLightMult(node)):
		return None
	for selectedNode in nuke.selectedNodes():
		selectedNode.setSelected(False)
	if xpos is None:
		xpos = node.xpos() + 100
	if ypos is None:
		ypos = node.ypos()
	if _lightMixUtils.isLightMix(node):
		tabs = _settings.LIGHTMIX_TABS
		knobNames = _settings.LIGHTMIX_LINKED_KNOB_LABELS_ORDERED
		if _lightMixUtils.isLightMixFur(node):
			tabs = _settings.LIGHTMIX_FUR_TABS
	else:
		tabs = _settings.LIGHTMULT_TABS
		knobNames = _settings.LIGHTMULT_LINKED_KNOB_LABELS_ORDERED
	passNames = [passObj.get("name") for tabObj in tabs for passObj in tabObj.get("passes")]
	knobNames += _settings.LIGHTMIX_SWITCH_KNOB_SUFFIXES
	nukescripts.clear_selection_recursive()
	node.setSelected(True)
	childTempPath = "/tmp/lightMixChild.nk"
	nuke.nodeCopy(childTempPath)
	node.setSelected(False)
	nuke.nodePaste(childTempPath)
	if os.path.exists(childTempPath):
		os.remove(childTempPath)
	childNode = nuke.selectedNode()
	childNode.readKnobs(node.writeKnobs(nuke.TO_SCRIPT | nuke.WRITE_ALL))
	childNode.setName(node.name())
	childNode["disable"].setExpression("parent.{0}.disable".format(node.name()))
	for passName in passNames:
		for knobName in knobNames:
			fullKnobName = "{0}_{1}".format(passName, knobName)
			if node.knobs().get(fullKnobName):
				# ensure that 4-tuple knobs are fully exposed
				if childNode[fullKnobName].Class() == "AColor_Knob":
					childNode[fullKnobName].setSingleValue(False)
				linkKnobName = fullKnobName
				nodeLocation = "parent"
				# link knobs refer to knobs INSIDE our group, so they need to be expressioned up another "parent" level
				if node.knobs().get(fullKnobName).Class() == "Link_Knob":
					nodeLocation = "parent.parent"
					linkKnobName = node.knobs().get(fullKnobName).getLink()
				childNode[fullKnobName].setExpression("{0}.{1}.{2}".format(nodeLocation, node.name(), linkKnobName))
	childNode.setXYpos(xpos, ypos)
	childNode.setSelected(True)
	return childNode


def createLightMixNode(numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS, type="lightMix", forceGroup=False):
	""" Creates a lightMix node for the given number of lights

		Keyword Args: numLights (int): number of lights for which to build a lightMix node

		Returns:
			lightMixNode (node): Group node representing our lightMix
	"""
	_lightMixCallbacks.removeCallbacks()
	numLights = max(1, min(numLights, _settings.LIGHTMIX_MAX_NUM_LIGHTS))
	# create a basic group to house our lightMix/lightMult (only used to prebuild nodes)
	if forceGroup:
		lightMixNode = nuke.createNode("Group", "tile_color {0} name {1}".format(_settings.LIGHTMIX_TILE_COLOR, type), inpanel=False)
		_buildInnerTree(lightMixNode, numLights=numLights, type=type)
	# otherwise create a lightMult Gizmo as needed
	elif type == "lightMult":
		lightMixNode = nuke.createNode(type, "tile_color {0}".format(_settings.LIGHTMIX_TILE_COLOR), inpanel=False)
		_lightMixUtils.setNumVisibleLights(lightMixNode, numLights=numLights)
	# otherwise create a lightMix "Gizmo" (really, a pre-built Group) as needed
	else:
		try:
			lightMixGizmoName = "{0}_{1}lights".format(type, numLights)
			lightMixNode = nuke.createNode(lightMixGizmoName, "tile_color {0} name {1}1".format(_settings.LIGHTMIX_TILE_COLOR, type), inpanel=False)
		# if we fail to load a pre-built lightMix node, just build a new one from scratch
		except RuntimeError:
			lightMixNode = nuke.createNode("Group", "tile_color {0} name {1}1".format(_settings.LIGHTMIX_TILE_COLOR, type), inpanel=False)
			_buildInnerTree(lightMixNode, numLights=numLights, type=type)
	# deselect node so that we can create several in a series without confused wirings
	lightMixNode.setSelected(False)
	_lightMixCallbacks.addCallbacks()
	# ensure that knob flags/etc are initialised correctly
	_lightMixCallbacks.lightMixStartupCheck(node=lightMixNode)
	return lightMixNode


def createLightMixNodes(nodes=None, type=None, inpanel=True, showWaitCursor=True):
	""" Creates lightMix nodes underneath each of the input nodes (or single floating lightMix if no nodes passed in)
		(This is a wrapper to allow testing of the core logic without showing the wait cursor)

		Keyword Args:
			nodes (list): nodes under which to create lightMix nodes
			type (string): "lightMix" by default, other options include: "lightMult"

		Returns:
			lightMixNodes (list): list of created lightMix nodes
	"""
	if not nuke.GUI:
		showWaitCursor = False
	createlightMixFunc = _createLightMixNodesWaitCursor if showWaitCursor else _createLightMixNodes
	return createlightMixFunc(nodes=nodes, type=type, inpanel=inpanel)


@_pyqtUtils.showWaitCursor
def _createLightMixNodesWaitCursor(nodes=None, type=None, inpanel=True):
	""" Creates lightMix nodes underneath each of the input nodes (or single floating lightMix if no nodes passed in)
		(This is a wrapper to show the wait cursor while creating lightMix nodes)

		Keyword Args:
			nodes (list): nodes under which to create lightMix nodes
			type (string): "lightMix" by default, other options include: "lightMult"

		Returns:
			lightMixNodes (list): list of created lightMix nodes
	"""
	return _createLightMixNodes(nodes=nodes, type=type, inpanel=inpanel)


def _createLightMixNodes(nodes=None, type=None, inpanel=True):
	""" Creates lightMix nodes underneath each of the input nodes (or single floating lightMix if no nodes passed in)

		Keyword Args:
			nodes (list): nodes under which to create lightMix nodes
			type (string): "lightMix" by default, other options include: "lightMult"

		Returns:
			lightMixNodes (list): list of created lightMix nodes
	"""
	type = type or "lightMix"
	lightMixNodes = []
	# deselect all selectedNodes
	for node in nuke.selectedNodes():
		node.setSelected(False)
	nuke.Undo.begin()
	nuke.Undo.name("create {0} node(s)".format(type))
	nodes = nodes or []
	nodes = [node for node in nodes if node.Class() == "Group"]
	# if no nodes provided, just create a single lightMix node
	if not nodes:
		lightMixNodes.append(createLightMixNode(numLights=_settings.LIGHTMIX_DEFAULT_NUM_LIGHTS, type=type))
	# otherwise, drop a lightMix under each provided node
	else:
		for node in nodes:
			# try to grab numLights from set of input channels
			numLights = _settings.LIGHTMIX_DEFAULT_NUM_LIGHTS
			if node.channels():
				lightNumbers = []
				for layerName in nuke.layers(node):
					if re.match(r"^(diff|spec)Multi[0-9]*$", layerName):
						try:
							lightNumber = int(layerName.split("Multi")[-1])
							lightNumbers.append(lightNumber)
						except ValueError:
							continue
				# number of lights in stream is highest multi chan number + 1 (i.e. diffMulti5 is highest? total lights is 6)
				if lightNumbers:
					numLights = max(lightNumbers) + 1
			# select the input node so that lightMix node falls directly below
			node.setSelected(True)
			lightMixNode = createLightMixNode(numLights=numLights, type=type)
			lightMixNode.setXYpos(node.xpos() + old_div((node.screenWidth() - lightMixNode.screenWidth()),2), node.ypos() + node.screenHeight() + 20)
			lightMixNodes.append(lightMixNode)
	nuke.Undo.end()
	# select newly created lightMix nodes, show control panel if asked
	for node in lightMixNodes:
		node.setSelected(True)
	if inpanel:
		for node in lightMixNodes:
			node.showControlPanel()
	return lightMixNodes
