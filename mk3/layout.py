from absl import app, flags

from kbtb.keyboard import save_keyboard
from kbtb.keyboard_pb2 import Keyboard
from kbtb.layout import (
    between_pose,
    grid,
    holes_between_keys,
    mirror_keys,
    pose_closest_point,
    project_to_outline,
    rotate_keys,
)
from kbtb.matrix import optimize_matrix_pins
from kbtb.outline import generate_outline_tight

FLAGS = flags.FLAGS
flags.DEFINE_string("output", None, "Output path.")
flags.DEFINE_enum(
    "variant",
    "atmega32u4",
    ["atmega32u4", "stm32f072", "atmega328p", "rp2040"],
    "Board variant",
)
flags.DEFINE_enum("format", "json", ["json", "bin", "text"], "Spec output format.")


def layout():
    variant_configs = {
        "atmega32u4": (Keyboard.CONTROLLER_ATMEGA32U4, "flitter-mk3a"),
        "stm32f072": (Keyboard.CONTROLLER_STM32F072, "flitter-mk3s"),
        "atmega328p": (Keyboard.CONTROLLER_ATMEGA328, "flitter-mk3p"),
        "rp2040": (Keyboard.CONTROLLER_RP2040, "flitter-mk3r"),
    }
    controller, label = variant_configs[FLAGS.variant]

    kb = Keyboard(
        name="flitter-mk3",
        controller=controller,
        switch=Keyboard.SWITCH_CHERRY_MX,
        hole_diameter=2.4,
        info_text=f"{label}\npeterklein.dev",
    )

    pitch = 19.05
    column_offsets = [x * 1.6 for x in [-1.0, 0.0, 5.0, 2.25, -4.8, -6.3]]

    keys = [
        *(grid(x, 3, y_offset=column_offsets[x]) for x in range(6)),
        *(grid(x, 2, y_offset=column_offsets[x]) for x in range(6)),
        *(grid(x, 1, y_offset=column_offsets[x]) for x in range(6)),
        *(
            grid(
                x,
                arc_radius=90,
                x_offset=-0.65 * pitch,
                y_offset=column_offsets[0] + 1,
            )
            for x in range(3)
        ),
    ]

    for key in mirror_keys(rotate_keys(keys, angle=51)):
        kb.keys.append(key)

    for hole in holes_between_keys(
        kb.keys,
        (
            (1, 12),
            (12, 25),
            (5, 16),
            (29, 38),
            (30, 39),
            (6, 19),
            (10, 23),
            (23, 34),
        ),
    ):
        kb.hole_positions.append(hole)

    outline = generate_outline_tight(
        kb,
        outline_concave=80,
        outline_convex=1.5,
    )

    kb.connector_pose.CopyFrom(
        pose_closest_point(outline, between_pose(kb.keys[5].pose, kb.keys[6].pose))
    )
    kb.controller_pose.CopyFrom(between_pose(kb.keys[17].pose, kb.keys[18].pose))

    row_nets = (0, 5, 6, 7)
    col_nets = list(reversed((1, 2, 3, 4, 8, 9, 10, 11, 12, 13, 14, 15)))
    for i, key in enumerate(kb.keys):
        key.controller_pin_low = row_nets[i // 12]
        key.controller_pin_high = col_nets[(i % 12) + (3 if i // 12 == 3 else 0)]

    for x, y in outline.coords:
        kb.outline_polygon.add(x=x, y=y)

    if FLAGS.variant == "rp2040":
        optimize_matrix_pins(kb)

    kb.info_pose.CopyFrom(
        project_to_outline(
            outline,
            between_pose(kb.keys[25].pose, kb.keys[36].pose),
            offset=-4,
        )
    )

    kb.qmk.layout = "split_3x6_3"
    kb.qmk.layout_sequence[:] = list(range(42))

    return kb


def main(argv):
    del argv
    save_keyboard(layout(), FLAGS.output, FLAGS.format)


if __name__ == "__main__":
    app.run(main)
