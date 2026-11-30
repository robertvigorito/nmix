"""
This module defines a number of constants used across the various lightMix modules.

Most important are the "_KNOB_PATH" constants, as these define the callable location for our lightMix-centric widgets.
(If these module paths are incorrect, the UI will not load correctly!)

The "_TILE_COLOR" constants can be altered to update lightMix colours over time.

The remaining constants define the number/name of aov's as displayed in lightMix.
"""
import copy
# path to constructors for our PyCustom knobs
LIGHTMIX_TABLE_KNOB_PATH = "mpc.nuke.compTools.comp.lightMix._widgets.tabWidget.LightMixTabWidget()"
LIGHTMIX_FILELINK_KNOB_PATH = "mpc.nuke.compTools.comp.lightMix._widgets.fileLinkButton.LightMixFileLinkPushButton()"
# lightMix nodes default to four lights
LIGHTMIX_DEFAULT_NUM_LIGHTS = 4
LIGHTMIX_MAX_NUM_LIGHTS = 20
# lightMix colors
LIGHTMIX_TILE_COLOR = 65535
LIGHTMIX_INTERNAL_FONT_COLOR = 4294902015
LIGHTMIX_INTERNAL_TILE_COLOR = 255
LIGHTMIX_BACKDROPNODE_TILE_COLOR = 910315007
# colors of our "..._file_link" knobs
LIGHTMIX_FILE_LINK_COLORS = {
	"local": "#FFC800",
	"file": "#26C800",
	"default": "",
}
# height of our lightMix table widget
LIGHTMIX_TABLE_WIDGET_MAX_HEIGHT = 165
LIGHTMULT_TABLE_WIDGET_MAX_HEIGHT = 140
# height of the advanced tab within our lightMix tab widget
LIGHTMIX_ADVANCED_WIDGET_MAX_HEIGHT = 280
LIGHTMULT_ADVANCED_WIDGET_MAX_HEIGHT = 210
LIGHTMIX_DEFAULT_ZERO_KNOB_NAMES = ["add", "offset", "exposure", "stops"]
# names/labels for our available lightMix grading knobs
LIGHTMIX_LINKED_KNOB_LABELS_ORDERED = ["gain", "multiply", "offset", "gamma", "saturation"]
LIGHTMIX_LINKED_KNOB_LABEL_TO_NAME = {
	"gain": "white",
	"offset": "add",
	"multiply": "multiply",
	"gamma": "gamma",
	"saturation": "saturation",
}
LIGHTMULT_LINKED_KNOB_LABELS_ORDERED = ["color", "exposure", "diffuse", "specular"]
LIGHTMULT_LINKED_KNOB_LABEL_TO_NAME = {
	"color": "value",
	"exposure": "stops",
	"diffuse": "strength",
	"specular": "strength",
}
LIGHTMIX_KNOB_LABEL_TO_KNOB_CLASS = {
	"gain": "AColor_Knob",
	"multiply": "AColor_Knob",
	"offset": "AColor_Knob",
	"gamma": "AColor_Knob",
	"saturation": "Array_Knob",
	"color": "AColor_Knob",
	"exposure": "Array_Knob",
	"diffuse": "Array_Knob",
	"specular": "Array_Knob",
}
# determines whether custom knobs should be made visible on Group nodes made from the lightMult gizmo
LIGHTMULT_CUSTOM_KNOBS_VISIBLE_ON_GROUP = False
# list of shading aov's to be exposed
LIGHTMIX_SHADING_LAYERS = ["diffCol", "diffDir", "diffInd", "emission", "subsurface", "specDir", "specInd", "leftovers"]
LIGHTMIX_DIFFUSE_LAYERS_WITH_GRADED_COUNTERPARTS = ["diffCol", "diffDir", "diffInd", "subsurface"]
LIGHTMIX_SPECULAR_LAYERS_WITH_GRADED_COUNTERPARTS = ["specDir", "specInd"]
LIGHTMIX_DIFFCOL_GRADED_MULTIPLIED_LAYERS = ["subsurface_graded", "diffInd_graded", "diffDir_graded"]
# dictionary of tab names to the knobPrefixes displayed within
TAB_NAME_TO_KNOB_PREFIX = {
	"multiLights": "multi",
	"diffuse": "diffMulti",
	"specular": "specMulti",
	"specular direct": "specDirMulti",
	"specular indirect": "specIndMulti",
	"shading": None,
}
# dictionary of row names to corresponding knobSuffixes
ROW_NAME_TO_KNOB_SUFFIX = {
	"edit": "group_visible",
	"mute": "mute",
	"solo": "solo",
	"comped": "comped",
	"graded": "cc_disable",
}
# defines tabs to be contained in lightMix nodes
LIGHTMIX_TABS = [
	{
		"label": "MultiLights",
		"name": "multiLights",
		"passes": [
			{"name": "multi0", "label": "multi0 grade"},
			{"name": "multi1", "label": "multi1 grade"},
			{"name": "multi2", "label": "multi2 grade"},
			{"name": "multi3", "label": "multi3 grade"},
			{"name": "multi4", "label": "multi4 grade"},
			{"name": "multi5", "label": "multi5 grade"},
			{"name": "multi6", "label": "multi6 grade"},
			{"name": "multi7", "label": "multi7 grade"},
			{"name": "multi8", "label": "multi8 grade"},
			{"name": "multi9", "label": "multi9 grade"},
			{"name": "multi10", "label": "multi10 grade"},
			{"name": "multi11", "label": "multi11 grade"},
			{"name": "multi12", "label": "multi12 grade"},
			{"name": "multi13", "label": "multi13 grade"},
			{"name": "multi14", "label": "multi14 grade"},
			{"name": "multi15", "label": "multi15 grade"},
			{"name": "multi16", "label": "multi16 grade"},
			{"name": "multi17", "label": "multi17 grade"},
			{"name": "multi18", "label": "multi18 grade"},
			{"name": "multi19", "label": "multi19 grade"},
		]
	},
	{
		"label": "Diffuse",
		"name": "diffuse",
		"passes": [
			{"name": "diffMulti0", "label": "multi0 diffuse grade"},
			{"name": "diffMulti1", "label": "multi1 diffuse grade"},
			{"name": "diffMulti2", "label": "multi2 diffuse grade"},
			{"name": "diffMulti3", "label": "multi3 diffuse grade"},
			{"name": "diffMulti4", "label": "multi4 diffuse grade"},
			{"name": "diffMulti5", "label": "multi5 diffuse grade"},
			{"name": "diffMulti6", "label": "multi6 diffuse grade"},
			{"name": "diffMulti7", "label": "multi7 diffuse grade"},
			{"name": "diffMulti8", "label": "multi8 diffuse grade"},
			{"name": "diffMulti9", "label": "multi9 diffuse grade"},
			{"name": "diffMulti10", "label": "multi10 diffuse grade"},
			{"name": "diffMulti11", "label": "multi11 diffuse grade"},
			{"name": "diffMulti12", "label": "multi12 diffuse grade"},
			{"name": "diffMulti13", "label": "multi13 diffuse grade"},
			{"name": "diffMulti14", "label": "multi14 diffuse grade"},
			{"name": "diffMulti15", "label": "multi15 diffuse grade"},
			{"name": "diffMulti16", "label": "multi16 diffuse grade"},
			{"name": "diffMulti17", "label": "multi17 diffuse grade"},
			{"name": "diffMulti18", "label": "multi18 diffuse grade"},
			{"name": "diffMulti19", "label": "multi19 diffuse grade"},
		]
	},
	{
		"label": "Specular",
		"name": "specular",
		"passes": [
			{"name": "specMulti0", "label": "multi0 specular grade"},
			{"name": "specMulti1", "label": "multi1 specular grade"},
			{"name": "specMulti2", "label": "multi2 specular grade"},
			{"name": "specMulti3", "label": "multi3 specular grade"},
			{"name": "specMulti4", "label": "multi4 specular grade"},
			{"name": "specMulti5", "label": "multi5 specular grade"},
			{"name": "specMulti6", "label": "multi6 specular grade"},
			{"name": "specMulti7", "label": "multi7 specular grade"},
			{"name": "specMulti8", "label": "multi8 specular grade"},
			{"name": "specMulti9", "label": "multi9 specular grade"},
			{"name": "specMulti10", "label": "multi10 specular grade"},
			{"name": "specMulti11", "label": "multi11 specular grade"},
			{"name": "specMulti12", "label": "multi12 specular grade"},
			{"name": "specMulti13", "label": "multi13 specular grade"},
			{"name": "specMulti14", "label": "multi14 specular grade"},
			{"name": "specMulti15", "label": "multi15 specular grade"},
			{"name": "specMulti16", "label": "multi16 specular grade"},
			{"name": "specMulti17", "label": "multi17 specular grade"},
			{"name": "specMulti18", "label": "multi18 specular grade"},
			{"name": "specMulti19", "label": "multi19 specular grade"},
		]
	},
	{
		"label": "Shading",
		"name": "shading",
		"passes": [
			{"name": "diffCol", "label": "diffuse color grade"},
			{"name": "diffDir", "label": "diffuse direct grade"},
			{"name": "diffInd", "label": "diffuse indirect grade"},
			{"name": "emission", "label": "emission grade"},
			{"name": "subsurface", "label": "subsurface grade"},
			{"name": "specDir", "label": "specular direct grade"},
			{"name": "specInd", "label": "specular indirect grade"},
			{"name": "leftovers", "label": "leftovers grade"},
		]
	},
]

LIGHTMIX_FUR_TABS = copy.deepcopy(LIGHTMIX_TABS)
LIGHTMIX_FUR_TABS[2] = {
	"name": "specular direct",
	"passes": [
		{"name": "specDirMulti0", "label": "multi0 specular direct grade"},
		{"name": "specDirMulti1", "label": "multi1 specular direct grade"},
		{"name": "specDirMulti2", "label": "multi2 specular direct grade"},
		{"name": "specDirMulti3", "label": "multi3 specular direct grade"},
		{"name": "specDirMulti4", "label": "multi4 specular direct grade"},
		{"name": "specDirMulti5", "label": "multi5 specular direct grade"},
		{"name": "specDirMulti6", "label": "multi6 specular direct grade"},
		{"name": "specDirMulti7", "label": "multi7 specular direct grade"},
		{"name": "specDirMulti8", "label": "multi8 specular direct grade"},
		{"name": "specDirMulti9", "label": "multi9 specular direct grade"},
		{"name": "specDirMulti10", "label": "multi10 specular direct grade"},
		{"name": "specDirMulti11", "label": "multi11 specular direct grade"},
		{"name": "specDirMulti12", "label": "multi12 specular direct grade"},
		{"name": "specDirMulti13", "label": "multi13 specular direct grade"},
		{"name": "specDirMulti14", "label": "multi14 specular direct grade"},
		{"name": "specDirMulti15", "label": "multi15 specular direct grade"},
		{"name": "specDirMulti16", "label": "multi16 specular direct grade"},
		{"name": "specDirMulti17", "label": "multi17 specular direct grade"},
		{"name": "specDirMulti18", "label": "multi18 specular direct grade"},
		{"name": "specDirMulti19", "label": "multi19 specular direct grade"},
	]
}
LIGHTMIX_FUR_TABS.insert(3, {
	"name": "specular indirect",
	"passes": [
		{"name": "specIndMulti0", "label": "multi0 specular indirect grade"},
		{"name": "specIndMulti1", "label": "multi1 specular indirect grade"},
		{"name": "specIndMulti2", "label": "multi2 specular indirect grade"},
		{"name": "specIndMulti3", "label": "multi3 specular indirect grade"},
		{"name": "specIndMulti4", "label": "multi4 specular indirect grade"},
		{"name": "specIndMulti5", "label": "multi5 specular indirect grade"},
		{"name": "specIndMulti6", "label": "multi6 specular indirect grade"},
		{"name": "specIndMulti7", "label": "multi7 specular indirect grade"},
		{"name": "specIndMulti8", "label": "multi8 specular indirect grade"},
		{"name": "specIndMulti9", "label": "multi9 specular indirect grade"},
		{"name": "specIndMulti10", "label": "multi10 specular indirect grade"},
		{"name": "specIndMulti11", "label": "multi11 specular indirect grade"},
		{"name": "specIndMulti12", "label": "multi12 specular indirect grade"},
		{"name": "specIndMulti13", "label": "multi13 specular indirect grade"},
		{"name": "specIndMulti14", "label": "multi14 specular indirect grade"},
		{"name": "specIndMulti15", "label": "multi15 specular indirect grade"},
		{"name": "specIndMulti16", "label": "multi16 specular indirect grade"},
		{"name": "specIndMulti17", "label": "multi17 specular indirect grade"},
		{"name": "specIndMulti18", "label": "multi18 specular indirect grade"},
		{"name": "specIndMulti19", "label": "multi19 specular indirect grade"},
	]
})

LIGHTMULT_TABS = [LIGHTMIX_TABS[0]]


LIGHTMIX_SWITCH_KNOB_SUFFIXES = ["cc_disable", "mute", "solo"]
# simple tooltip to be displayed on lightMix node
LIGHTMIX_SIMPLE_TOOLTIP = """<font><b>lightMix</b><br>
The lightMix node is used to grade CG, from roughing in values, all the way to the final composite.
</font>"""
# simple tooltip to be displayed on lightMix node
LIGHTMULT_SIMPLE_TOOLTIP = """<font><b>lightMult</b><br>
The lightMult node is used to adjust the multiLights of a lighting render - once published, these adjustments can be read by Katana's "mpcLightMult" node.
</font>"""
# tooltip to be displayed on lightMix node
LIGHTMIX_TOOLTIP = """<font><b>lightMix</b><br>
The lightMix node is used to grade CG, from roughing in values, all the way to the final composite. <br><br>
<b>edit</b> (show/hide associated grading knobs)<br>
<b>solo</b> (shuffle given pass into RGB)<br>
<b>mute</b> (multiply given pass by zero)<br>
<b>graded</b> (enable/disable grading changes)<br>
-color code: clear => no edits; yellow => local edits; green => knobs match published values<br>
<b>comped</b> (enable/disable internal edits)<br>
-color code: purple => internal edits exist, clear otherwise<br><br>
-clicking on the name of any row will trigger all boxes within that row<br>
-right-clicking a column allows you to set knobs to file/default values, & jump inside node
</font>
"""
# tooltip to be displayed on lightMult node
LIGHTMULT_TOOLTIP = """<font><b>lightMult</b><br>
The lightMult node is used to adjust the multiLights of a lighting render - once published, these adjustments can be read by Katana's "mpcLightMult" node.<br><br>
<b>edit</b> (show/hide associated grading knobs)<br>
<b>solo</b> (shuffle given pass into RGB)<br>
<b>mute</b> (multiply given pass by zero)<br>
<b>graded</b> (enable/disable grading changes)<br>
-color code: clear => no edits; yellow => local edits; green => knobs match published values<br><br>
-clicking on the name of any row will trigger all boxes within that row<br>
-right-clicking a column allows you to set knobs to file/default values
</font>
"""
FILE_LINK_TOOLTIP = """ <font>indicates the status of grading knob to the right.<br>
"D" stands for "default" (knob is at its default value);<br>
"L" stands for "local" (a local change has been made);<br>
"F" stands for "file" (current value matches value from published lightMix).<br>
<br>
D = default (clear)<br>
L = local (yellow)<br>
F = file (green)</font>
"""
