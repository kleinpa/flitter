#!/bin/bash -ue

targets=(
    "//mk2:mk2.kicad_pcb"
    "//mk2:mk2.svg"
    "//mk2:mk2_plate_top.dxf"
    "//mk2:mk2_case.step"
    "//mk2:mk2_routed"
    "//mk3:mk3_atmega32u4.svg"
    "//mk3:mk3_atmega32u4.kicad_pcb"
    "//mk3:mk3_rp2040.kicad_pcb"
    "//mk3:mk3_atmega32u4_plate_top.dxf"
    "//mk3:mk3_atmega32u4_plate_bottom.dxf"
    "//mk3:mk3_atmega32u4_case.step"
    "//mk3:mk3_atmega32u4_case.stl"
    "//mk3/routed:mk3"
)
files=(
    "mk2/mk2.kicad_pcb"
    "mk2/mk2.svg"
    "mk2/mk2_plate_top.dxf"
    "mk2/mk2_case.step"
    "mk2/mk2_routed.zip"
    "mk3/mk3_atmega32u4.svg"
    "mk3/mk3_atmega32u4.kicad_pcb"
    "mk3/mk3_rp2040.kicad_pcb"
    "mk3/mk3_atmega32u4_plate_top.dxf"
    "mk3/mk3_atmega32u4_plate_bottom.dxf"
    "mk3/mk3_atmega32u4_case.step"
    "mk3/mk3_atmega32u4_case.stl"
    "mk3/routed/mk3.tar"
)

bazelisk build "${targets[@]}" "$@"
ws=$(bazelisk info workspace)
bin=$(bazelisk info bazel-bin)
rm -rf "${ws}/dist"
for path in "${files[@]}"; do
    mkdir -p "$(dirname "${ws}/dist/${path}")"
    cp "${bin}/${path}" "${ws}/dist/${path}"
done
