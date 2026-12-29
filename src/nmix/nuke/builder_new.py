"""
Build branch per light selection.


Node Controls
group
    gain
    multiple
    offset
    gamma
    saturation
    disable cc
    solo
    mute
"""


# Create a raw group

import nuke as _nuke


# print(_nuke.selectedNode()["tile_color"].value())

# Clean out old nodes in the group

for node in _nuke.allNodes("Group"):
    if node.name().startswith("Nmix"):
        _nuke.delete(node)

nmix_group = _nuke.createNode("Group", "name Nmix1 tile_color 65535")

ypos_offset = 100
YPOS_LONG_OFFSET = 1500


with nmix_group:
    input_node = _nuke.nodes.Input(tile_color=255)

    ypos = input_node.ypos() + 120

    # Create the premult node
    premult_node = _nuke.nodes.Premult(
        inputs=[input_node], tile_color=255, xpos=input_node.xpos(), ypos=input_node.ypos() - 50, channels="all"
    )

    dot_node = last_node = _nuke.nodes.Dot(
        inputs=[premult_node], tile_color=255, xpos=input_node.xpos() + 33, ypos=ypos
    )
    last_node = _nuke.nodes.Remove(
        inputs=[dot_node], tile_color=255, xpos=input_node.xpos(), ypos=YPOS_LONG_OFFSET - 50, channels="rgba"
    )
    for layer_number in range(4):
        xpos = dot_node.xpos() + 600
        xpos_non_dot = xpos - 33

        dot_node = _nuke.nodes.Dot(inputs=[dot_node], tile_color=255, xpos=xpos, ypos=ypos)
        shuffle_node = _nuke.nodes.Shuffle2(
            inputs=[dot_node], tile_color=255, xpos=xpos_non_dot, ypos=ypos + 25, in1=f"C_LS{layer_number}"
        )
        grade_node = _nuke.nodes.Grade(inputs=[shuffle_node], tile_color=255, xpos=xpos_non_dot, ypos=ypos + 50)
        saturation_node = _nuke.nodes.Saturation(inputs=[grade_node], tile_color=255, xpos=xpos_non_dot, ypos=ypos + 75)
        # saturation_node["disable"].setExpression("input.disable")

        # Last dot
        ypos_with_offset = YPOS_LONG_OFFSET + (50 * layer_number)
        last_dot = _nuke.nodes.Dot(inputs=[saturation_node], tile_color=255, xpos=xpos, ypos=ypos_with_offset)
        shuffle_last_dot = _nuke.nodes.Dot(inputs=[last_dot], tile_color=255, xpos=xpos, ypos=ypos_with_offset + 25)

        # Likely need to be appended to the node as a group with linked
        merge_node = last_node = _nuke.nodes.Merge2(
            tile_color=255,
            inputs=[last_node, last_dot],
            xpos=input_node.xpos(),
            ypos=ypos_with_offset,
            operation="plus",
        )
        # Shuffle the result back into the appropriate layer if needed
        shuffle_back_node = last_node = _nuke.nodes.Shuffle2(
            inputs=[merge_node, shuffle_last_dot],
            tile_color=255,
            xpos=input_node.xpos(),
            ypos=ypos_with_offset + 25,
            in1="rgba",
            out1=f"C_LS{layer_number}",
            fromInput1="{1} B A",
        )
        for node in [shuffle_node, grade_node, saturation_node, merge_node, shuffle_back_node]:
            node.setName(f"{node.Class()}_LS{layer_number}")


        # Create a group knob
        group_knob = _nuke.Tab_Knob("Group", f"LS{layer_number} Group", 1)
        nmix_group.addKnob(group_knob)
        # Link the nodes to the group.
        for link_knob_name in ["white", "multiply", "add", "gamma"]:
            nmix_group.addKnob(grade_node[link_knob_name])
        # Add saturation knob to the group
        nmix_group.addKnob(saturation_node["saturation"])

        # Boolean, solo mute, disable cc
        disable_cc_knob = _nuke.Link_Knob("disable_cc", "Disable CC")
        disable_cc_knob.setLink(f"{grade_node.name()}.disable")

        # Create mute knob link
        mute_knob = _nuke.Link_Knob("mute", "Mute")
        mute_knob.setLink(f"{merge_node.name()}.disable")
        # No new line flag
        mute_knob.clearFlag(_nuke.STARTLINE)

        # Add boolean for solo
        nmix_group.addKnob(disable_cc_knob)
        nmix_group.addKnob(mute_knob)
        nmix_group.addKnob(_nuke.Boolean_Knob("solo", "Solo"))

        # End the group knob section
        end_group = _nuke.Tab_Knob("my_group_end", "", _nuke.TABENDGROUP)
        nmix_group.addKnob(end_group)

    # Create the premult node for the group
    premult_node = _nuke.nodes.Premult(
        inputs=[last_node], tile_color=255, xpos=input_node.xpos(), ypos=ypos_with_offset + 160, channels="all"
    )
    # Create the output node for the group
    output_node = _nuke.nodes.Output(
        inputs=[premult_node], tile_color=255, xpos=input_node.xpos(), ypos=ypos_with_offset + 200
    )
nmix_group["show_group_view"].setValue(True)
