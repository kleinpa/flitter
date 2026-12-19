"""flitter mk4: mk3's split 3x6+3 layout on Kailh Choc v1 switches (RP2040 only).

Changes from mk3:
  * Kailh Choc v1 (PG1350) switches on 18 x 17 mm Choc spacing.
  * A 20 mm gap between the halves: hands further apart, as on a true split.
  * Split angle flattened to 45 degrees (mk3: 51), which the wider hand spacing allows.
  * The outer two (pinky) columns 1 mm lower.
"""

from math import cos, radians, sin

from absl import app, flags

from kbtb.keyboard import save_keyboard
from kbtb.keyboard_pb2 import Keyboard
from kbtb.layout import (
    between_pose,
    grid,
    level_pose_on_outline,
    mirror_keys,
    pose_closest_point,
    project_to_outline,
    rotate_keys,
    switch_unit,
)
from kbtb.matrix import optimize_matrix_pins
from kbtb.mk4_router.passes import USB_NETS
from kbtb.mk4_router.ribbons import ribbon_ends
from kbtb.outline import generate_outline_tight

FLAGS = flags.FLAGS
flags.DEFINE_string("output", None, "Output path.")
flags.DEFINE_enum("format", "json", ["json", "bin", "text"], "Spec output format.")
flags.DEFINE_string("revision", "dev", "Board revision, printed on the silkscreen.")

SWITCH = Keyboard.SWITCH_KAILH_PG1350
SPLIT_ANGLE = 45.0        # degrees between the halves (mk3: 51)
HALF_GAP = 20.0           # mm between the halves at their closest point

# The left half's mounting holes, as (key, right, up) in mm from a key along its own axes.
# JLCPCB solders a standoff at each, beneath the board, so they can sit between switches.
MOUNTING_HOLES = (
    (2, -9.0, -8.5),  # at the corner of the tallest column's top two keys
    (4, 4.2, 11.2),  # just above the fifth column, clear of its diode
    (12, 9.0, -7.3),  # between the pinky columns' lower two rows
    (36, -12.0, 15.0),  # in the nook above the outer thumb key
    (38, -0.9, 15.5),  # above the inner thumb key
)


def point_from_key(key, dx, dy):
    r = radians(key.pose.r)
    return key.pose.x + dx * cos(r) - dy * sin(r), key.pose.y + dx * sin(r) + dy * cos(r)


def layout(revision):
    kb = Keyboard(
        name="flitter-mk4",
        controller=Keyboard.CONTROLLER_RP2040,
        switch=SWITCH,
        mounting_hardware=Keyboard.MOUNTING_SMT_STANDOFF_M2_3_5MM,
        hole_diameter=2.4,
        info_text=f"flitter-mk4 {revision}\npeterklein.dev",
    )

    pitch, pitch_y = switch_unit(SWITCH)
    # column stagger in mm: mk3's, with the outer two columns 1 mm lower
    column_offsets = [x * 1.6 for x in [-1.0, 0.0, 5.0, 2.25, -4.8, -6.3]]
    column_offsets[4] -= 1.0  # the outer two (pinky) columns: 1 mm lower than mk3
    column_offsets[5] -= 1.0

    keys = [
        *(grid(x, 3, y_offset=column_offsets[x], pitch=pitch, pitch_y=pitch_y) for x in range(6)),
        *(grid(x, 2, y_offset=column_offsets[x], pitch=pitch, pitch_y=pitch_y) for x in range(6)),
        *(grid(x, 1, y_offset=column_offsets[x], pitch=pitch, pitch_y=pitch_y) for x in range(6)),
        *(
            grid(
                x,
                arc_radius=90,
                x_offset=-0.65 * pitch,
                y_offset=column_offsets[0] + 1,
                pitch=pitch,
                pitch_y=pitch_y,
            )
            for x in range(3)
        ),
    ]

    for key in mirror_keys(
        rotate_keys(keys, angle=SPLIT_ANGLE),
        middle_space=HALF_GAP,
        keyboard_unit=(pitch, pitch_y),
    ):
        kb.keys.append(key)

    for key, dx, dy in MOUNTING_HOLES:
        x, y = point_from_key(kb.keys[key], dx, dy)
        kb.hole_positions.add(x=x, y=y)
        kb.hole_positions.add(x=-x, y=y)  # the halves mirror each other

    outline = generate_outline_tight(
        kb,
        outline_concave=80,
        outline_convex=1.5,
    )

    # On the centre line and level: the board is symmetric, but the nearest point on its
    # (polygonised) outline lands a hair off-centre, where the curved edge is tilted.
    near = pose_closest_point(outline, between_pose(kb.keys[5].pose, kb.keys[6].pose))
    kb.connector_pose.CopyFrom(level_pose_on_outline(outline, 0.0, near))
    kb.controller_pose.CopyFrom(between_pose(kb.keys[17].pose, kb.keys[18].pose))
    kb.controller_pose.y -= 12.7  # half an inch lower

    # Separate left/right grids: each half has its own 4 rows + 6 columns (20 nets), so
    # no matrix line crosses between the halves and each half wires into its own side
    # of the RP2040 (GP18..29 left, GP0..11 right).
    left_row_nets = (0, 5, 6, 7)
    right_row_nets = (16, 17, 18, 19)
    col_nets = list(reversed((1, 2, 3, 4, 8, 9, 10, 11, 12, 13, 14, 15)))
    for i, key in enumerate(kb.keys):
        row = i // 12
        pos = i - 36 if row == 3 else i % 12      # position within its row, left to right
        left = pos < (3 if row == 3 else 6)       # thumb row has 3 keys per half
        key.controller_pin_low = (left_row_nets if left else right_row_nets)[row]
        key.controller_pin_high = col_nets[(i % 12) + (3 if row == 3 else 0)]

    for x, y in outline.coords:
        kb.outline_polygon.add(x=x, y=y)

    # Routing, in order: the USB connector's block to the controller's; column ribbons
    # beneath each half's bottom main row; the matrix trunks; then every matrix line on
    # into its controller pin.
    kb.routing.passes.add().connect.nets[:] = USB_NETS

    # The ribbons run outer -> inner, ending just past the innermost column; pin
    # assignment then anchors those columns at the ribbon ends. The channel (key frame,
    # KiCad y-down) runs just below each Choc's centre hole.
    for keys in ([24, 25, 26, 27, 28, 29], [35, 34, 33, 32, 31, 30]):  # left half, right half
        rb = kb.routing.passes.add().ribbon
        rb.keys[:] = keys
        rb.lane_y = 2.4  # nearest lane, clear of the centre hole
        rb.lane_pitch = 0.83  # 0.55 mm trace + 0.28 mm gap
        rb.start_x = 2.0
        rb.end_x = 9.0
        rb.keepout_half_width = 6.6  # holes and pegs end at |x| = 6.45
        rb.keepout_top_y = -9.0
        rb.keepout_bottom_y = 1.72  # centre hole (3.429 mm) bottom edge

    # Side pads only (GP0..11 right, GP18..29 left): the bottom row faces the crystal.
    optimize_matrix_pins(kb, gpios=[*range(0, 12), *range(18, 30)], column_anchors=ribbon_ends(kb))
    kb.routing.passes.add().trunks.SetInParent()
    # Lines for the top and bottom rows turn up or down as they leave the controller.
    kb.routing.passes.add().fanin.fan_angle = 75
    # Ground vias last: into pockets of pour the traces wall off, along the edge, and
    # either side of the USB traces, wherever they fit.
    kb.routing.passes.add().stitch.fence_nets[:] = USB_NETS

    kb.info_pose.CopyFrom(
        project_to_outline(
            outline,
            between_pose(kb.keys[38].pose, kb.keys[39].pose),  # centred between the thumbs
            offset=-4,
        )
    )

    kb.qmk.layout = "split_3x6_3"
    kb.qmk.layout_sequence[:] = list(range(42))

    return kb


def main(argv):
    del argv
    save_keyboard(layout(FLAGS.revision), FLAGS.output, FLAGS.format)


if __name__ == "__main__":
    app.run(main)
