# nmix

nmix lets you relight a render in Nuke. It splits your render into its separate
lights, gives each one its own grade, and adds them back together. Make the key
warmer, turn the rim down or switch a light off, all without a re-render.

## Quick start

1. Select your render in the node graph.
2. In the Nodes menu, choose **wgid > nmix > Auto from AOVs**.
3. View the new nmix node.
4. Open a light in the node's properties and start grading.

nmix finds the lights for you, as long as they are named `LS0`, `LS1` and so on.

### Other ways to create it

- **Select AOVs...** lets you pick the lights yourself. Use this if yours have
  different names.
- **2 lights** to **20 lights** makes a node with that many lights.
- **With exposure** has the same choices, but every light starts in stops.

## Grading a light

Click a light's name to open its controls.

| Control | What it does |
|---|---|
| gain, multiply | Make the light brighter, darker or a different color |
| offset | Adds or takes away the same amount everywhere |
| gamma | Mostly changes the midtones |
| saturation | Makes the color stronger or weaker |
| disable cc | Turns your grade off so you can compare |
| solo | Shows only this light |
| mute | Turns this light off |
| use exposure | Lets you work in stops |

**Working in stops:** tick **use exposure** and the gain knob becomes **exposure**.
`+1` is twice as bright, `-1` is half as bright and `0` is no change. Your image
stays the same when you switch, unless the gain is animated or has an expression.

## The light table

The table at the top shows all your lights side by side, one column each.

| Button | What it does |
|---|---|
| **E** (edit) | Shows or hides the light's controls |
| **S** (solo) | Shows only this light. You can solo one at a time |
| **M** (mute) | Turns the light off |
| **G** (graded) | Turns the light's grade on or off |

The **G** button turns amber once you change a light, and has a line through it when
the grade is off.

### Shortcuts

- **Change several at once:** click and drag across the buttons.
- **Change every light:** click the row's name, such as **mute**.
- **Open or close a light's controls:** hold **Alt** and click **E**.
- **Find a light:** type part of its name in the filter box.
- **More options:** right-click a button to reset the light, open or close its
  controls, or jump to its nodes.

## Adding and removing lights

These buttons are in the **Advanced** tab. The lights you keep also keep their grades.

- **Add new lights** only shows up when your render has lights that aren't on the node
  yet, such as after a new version. One click adds them all.
- **Update lights...** lets you tick which lights from your render to use.
- **Add lights...** adds as many new lights as you ask for.
- **Remove lights...** lets you tick the lights you want to delete.

## Copying your grades to another shot

1. In the **Advanced** tab, click **Export** and choose where to save the file.
2. Open the other shot and select its nmix node.
3. In its **Advanced** tab, click **Import** and choose that file.

Grades go to the lights with the same name. All other lights stay as they were.

nmix remembers the file you chose. To use a different one, change or clear
**export file**.

## Common questions

**My image doesn't match the original beauty.**
nmix only adds up the lights on the node. Use **Update lights...** to check that none
are missing. Anything that isn't in a light, such as a separate emission pass, needs
to be added too.

**One of my lights is black.**
Your render probably doesn't have that light. Check its name against your render's
layers.

**A light's controls have disappeared.**
Click its **E** button to bring them back.

**I made a mess of a light.**
Right-click it in the table and choose **Reset to default**. You can also undo.

**nmix isn't in my menu.**
Ask your TD or pipeline team to set it up.
