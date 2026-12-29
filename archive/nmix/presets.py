"""Built-in channel schemas for nmix."""

from nmix.model import ChannelLayer, ChannelPreset

DEFAULT_LIGHT_COUNT = 20


def current_schema_preset(light_count: int = DEFAULT_LIGHT_COUNT) -> ChannelPreset:
    """Create the built-in lightMix channel schema.

    Args:
        light_count: Number of diffuse and specular light layers to include.

    Returns:
        A validated preset using the existing lightMix layer vocabulary.

    Raises:
        ValueError: If ``light_count`` is less than one.
    """
    if light_count < 1:
        raise ValueError("light_count must be at least one")

    layers = [
        ChannelLayer(
            name=f"diffMulti{index}",
            role="diffuse_light",
            light_index=index,
        )
        for index in range(light_count)
    ]
    layers.extend(
        ChannelLayer(
            name=f"specMulti{index}",
            role="specular_light",
            light_index=index,
        )
        for index in range(light_count)
    )
    layers.extend(
        ChannelLayer(name=name, role=role)
        for name, role in (
            ("diffCol", "diffuse_color"),
            ("diffDir", "diffuse_direct"),
            ("diffInd", "diffuse_indirect"),
            ("emission", "emission"),
            ("subsurface", "subsurface"),
            ("specDir", "specular_direct"),
            ("specInd", "specular_indirect"),
            ("leftovers", "leftovers"),
        )
    )
    return ChannelPreset(name="current_schema", layers=tuple(layers))
