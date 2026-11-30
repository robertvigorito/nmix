from builtins import str
import nuke
from mpc.nuke.compTools.comp.lightMix import (
	utils as _lightMixUtils,
	_settings,
)
from mpc import logging as _logging
_log = _logging.getLogger()



def lightMixKnobChanged():
	""" Refreshes lightmix_table/"...file_link" knobs; keeps solo knobs mutually exclusive """
	tn = nuke.thisNode()
	tk = nuke.thisKnob()
	try:
		if not (_lightMixUtils.isLightMix(tn) or _lightMixUtils.isLightMult(tn)):
			return False
	# handle case that our node is being deleted
	except ValueError:
		_log.info("lightMix knobChanged called on deleted node")
		return None
	# if we enable a solo knob, disable all other solo knobs
	# check that knob is not expressioned, otherwise we hit a runtime error when checking its value on nodePaste
	if tk.name().endswith("_solo") and not tk.hasExpression() and tk.value():
		for name, knob in tn.knobs().items():
			if knob == tk or not name.endswith("_solo"):
				continue
			if not knob.hasExpression() and knob.value():
				knob.setValue(False)
	# refresh table if we hit a dependency knob
	for substring in ["asseturi", "inputchange", "solo", "mute", "cc_disable"]:
		if substring in tk.name().lower():
			_lightMixUtils.refreshLightMixTable(node=tn)
			return True
	# refresh our file_link knobs if source/linked knobs change
	knobNameSubstrings = list(_settings.LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME.keys())
	knobNameSubstrings.extend(list(_settings.LIGHTMULT_LINKED_KNOB_LABEL_TO_NAME.keys()))
	if tk.label() in knobNameSubstrings:
		fileLinkKnob = tn.knobs().get("{0}_file_link".format(tk.label()))
		if fileLinkKnob and fileLinkKnob.getObject():
			fileLinkKnob.getObject().refresh()
	# refresh our file_link knobs if underlying "_file" knobs change
	if tk.name().endswith("_file"):
		fileLinkKnob = tn.knobs().get("{0}_link".format(tk.name()))
		if fileLinkKnob and fileLinkKnob.getObject():
			fileLinkKnob.getObject().refresh()
	return True


def _refreshLightMixIndicators(lightMixNode):
	""" Refreshes indicators for given lightMix node

		Args:
			lightMixNode (node): the (potential) lightMix node for which to refresh indicators
	"""
	if not _lightMixUtils.isLightMix(lightMixNode):
		return
	indicators = nuke.expression("(keys?1:0)+(has_expression?2:0)+(clones?2:0)+(viewsplit?32:0)")
	outputNodes = [child for child in lightMixNode.nodes() if child.Class() == "Output" and child.input(0)]
	#use "M" indicator (for modified!) to signify internal node count has changed
	if len(outputNodes) != 1:
		indicators += 4
	else:
		lightmixEdited = False
		output = outputNodes[0]
		#check current nodes in our group against a known constant
		spineNodes = [output]
		while spineNodes[-1].input(0):
			spineNodes.append(spineNodes[-1].input(0))
		spineCopyNodes = [spineNode for spineNode in spineNodes if spineNode.Class() == "Copy" and not(spineNode["from0"].value() == "alpha" and spineNode["to0"].value() == "alpha")]
		for copyNode in spineCopyNodes:
			muteNode = copyNode.input(1)
			if not muteNode or muteNode.Class() != "Multiply" or not muteNode.input(0) or not muteNode.input(0).Class() == "Dot":
				lightmixEdited = True
				break
			nodeBeforeDot = muteNode.input(0).input(0)
			if not nodeBeforeDot or nodeBeforeDot.Class() not in ["Grade", "Saturation"] or not nodeBeforeDot['disable'].hasExpression():
				lightmixEdited = True
				break
		if lightmixEdited:
			indicators += 4
	# MUST be called this way - node["indicators"].setValue throws an error when given node locked in LiveGroup
	nuke.knob("this.indicators", str(indicators))



def _refreshLightMultIndicators(lightMultNode):
	""" Refreshes indicators for given lightMix node

		Args:
			lightMixNode (node): the (potential) lightMult node for which to refresh indicators
	"""
	if not _lightMixUtils.isLightMult(lightMultNode):
		return
	indicators = nuke.expression("(keys?1:0)+(has_expression?2:0)+(clones?2:0)+(viewsplit?32:0)")
	# MUST be called this way - node["indicators"].setValue throws an error when given node locked in LiveGroup
	nuke.knob("this.indicators", str(indicators))


def refreshIndicators(node):
	""" Calls the appropriate refresh function, depending on node type

		Args:
			node (nuke.nodes): a Group or lightMult node, for which to refresh indicators
	"""
	if _lightMixUtils.isLightMix(node):
		_refreshLightMixIndicators(node)
	else:
		_refreshLightMultIndicators(node)


def lightMixAutolabel():
	""" Dedicated autolabel function for a lightMix node

		Returns:
			autolabel (string): label to be display on current context node
	"""
	tn = nuke.thisNode()
	if not (_lightMixUtils.isLightMix(tn) or _lightMixUtils.isLightMult(tn)):
		return
	refreshIndicators(tn)
	label = [tn.name()]
	if tn["label"].value():
		label.append(tn["label"].value())
	autolabel = '\n'.join(label)
	return autolabel


def lightMixInnardKnobChanged():
	""" Callback to refresh widgets/autolabels for lightMix/Mult nodes """
	tk = nuke.thisKnob()
	tg = nuke.thisGroup()
	tn = nuke.thisNode()
	# ensure this knob is either inside any lightMix or inside a lightMult with properties panel open
	try:
		if tn == tg or not (_lightMixUtils.isLightMix(tg) or (_lightMixUtils.isLightMult(tg) and tg.shown())):
			return
		if _lightMixUtils.isLightMix(tg):
			knobNames = list(_settings.LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME.values())
		else:
			knobNames = list(_settings.LIGHTMULT_LINKED_KNOB_LABEL_TO_NAME.values())
	# handle case that our container node is being deleted
	except ValueError:
		return
	if tk.name() in knobNames:
		linkKnobs = [knob for knob in list(tg.knobs().values()) if knob.Class() == "Link_Knob" and knob.getLink() and knob.getLink() in tk.fullyQualifiedName()]
		linkKnob = linkKnobs[0] if len(linkKnobs) == 1 else None
		if linkKnob:
			fileLinkKnob = tg.knobs().get("{0}_file_link".format(linkKnob.name()))
			if fileLinkKnob and fileLinkKnob.getObject():
				fileLinkKnob.getObject().refresh()
				_lightMixUtils.refreshLightMixTable(node=tg)
	# refresh our Group autolabel and our table (for the "comped" section) on internal-input-change
	elif tk.name() == "inputChange":
		tg["autolabel"].setValue(None)
	if tk.name() in ("autolabel", "disable", "inputChange"):
		_lightMixUtils.refreshLightMixTable(node=tg)


def lightMixInnardCreated():
	""" Callback to refresh indicators for parent lightMixes when a child is created within """
	try:
		tg = nuke.thisGroup()
		# ensure that we are a node within a lightMix node
		if not _lightMixUtils.isLightMix(tg):
			return
		_lightMixUtils.refreshLightMixTable(node=tg)
	# handle case that our container node is being deleted
	except ValueError:
		return


def lightMixInnardDeleted():
	""" Callback to refresh indicators for parent lightMixes when their children are changed """
	# ensure that we are inside a lightMix node
	try:
		tg = nuke.thisGroup()
		if not _lightMixUtils.isLightMix(tg):
			return
		_lightMixUtils.refreshLightMixTable(node=tg)
	# handle case that our container node is being deleted
	except ValueError:
		return


def lightMixStartupCheck(node=None):
	""" Ensures that PyCustom knob values match current code paths in globals """
	if not node:
		node = nuke.thisNode()
	if not node or not (_lightMixUtils.isLightMix(node) or _lightMixUtils.isLightMult(node)):
		return
	# ensure lightmix_table knob is set to correct code path!!
	if node.knobs().get("lightMix_table") and node["lightMix_table"].value() != _settings.LIGHTMIX_TABLE_KNOB_PATH:
		node["lightMix_table"].setValue(_settings.LIGHTMIX_TABLE_KNOB_PATH)
	if node.knobs().get("lightMult_table") and node["lightMult_table"].value() != _settings.LIGHTMIX_TABLE_KNOB_PATH:
		node["lightMult_table"].setValue(_settings.LIGHTMIX_TABLE_KNOB_PATH)
	if _lightMixUtils.isLightMix(node):
		knobLabels = list(_settings.LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME.keys())
	else:
		knobLabels = list(_settings.LIGHTMULT_LINKED_KNOB_LABEL_TO_NAME.keys())
	# ensure file_link knobs are set to correct code path!!
	for passName in [passObj.get("name") for tab in _settings.LIGHTMIX_TABS for passObj in tab.get("passes")]:
		for knobLabel in knobLabels:
			fileLinkKnobName = "{0}_{1}_file_link".format(passName, knobLabel)
			fileLinkKnob = node.knobs().get(fileLinkKnobName)
			if fileLinkKnob and fileLinkKnob.value() != _settings.LIGHTMIX_FILELINK_KNOB_PATH:
				fileLinkKnob.setValue(_settings.LIGHTMIX_FILELINK_KNOB_PATH)
	_lightMixUtils.refreshLightMixTable(node=node)


def addCallbacks():
	""" Adds all of our lightMix-related callbacks """
	# knobChanged to manage "solo" behavior and also update indicators
	for nodeClass in ("Group", "lightMult"):
		nuke.addKnobChanged(lightMixKnobChanged, nodeClass=nodeClass)
		nuke.addAutolabel(lightMixAutolabel, nodeClass=nodeClass)
	# knobChanged to manage changes to innards of lightMixes
	nuke.addKnobChanged(lightMixInnardKnobChanged)
	nuke.addOnCreate(lightMixInnardCreated)
	nuke.addOnDestroy(lightMixInnardDeleted)


def removeCallbacks():
	""" Removes all of our lightMix-related callbacks """
	# knobChanged to manage "solo" behavior and also update indicators
	for nodeClass in ("Group", "lightMult"):
		nuke.removeKnobChanged(lightMixKnobChanged, nodeClass=nodeClass)
		nuke.removeAutolabel(lightMixAutolabel, nodeClass=nodeClass)
		nuke.removeOnCreate(lightMixStartupCheck, nodeClass=nodeClass)
	# knobChanged to manage changes to innards of lightMixes
	nuke.removeKnobChanged(lightMixInnardKnobChanged)
	nuke.removeOnCreate(lightMixInnardCreated)
	nuke.removeOnDestroy(lightMixInnardDeleted)



nuke.addOnCreate(lightMixStartupCheck, nodeClass="Group")
nuke.addOnCreate(lightMixStartupCheck, nodeClass="lightMult")
# add callbacks whenever Nuke script is loaded/created
nuke.addOnCreate(addCallbacks, nodeClass="Root")
# set knob defaults whenever Nuke script is loaded/created
nuke.addOnCreate(_lightMixUtils.setupLightMixKnobDefaults, nodeClass="Root")
# remove callbacks on script close so that we do not get "value not attached to Python object" errors
nuke.addOnScriptClose(removeCallbacks)


try:
	# override the standard "Expand Group" command so that we can specially expand lightMix nodes
	groupMenu = nuke.menu("Nuke").menu("Edit").menu("Node").menu("Group")
	if groupMenu:
		groupMenu.addCommand("Expand Group", "_ctComp.lightMix.build.expandNodes(nuke.selectedNodes())", "ctrl+alt+g")
# ignore case where nuke module does not exist (i.e. we are import this module via nukeStartup)
# ignore case where groupMenu does not exist (i.e. we are in terminal mode)
except (AttributeError, RuntimeError):
	pass
