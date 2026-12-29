#!/usr/bin/env bash
set -euo pipefail
source_dir=${1:?prepared source path}
build_dir=${2:?new build path}
results=${3:?results path}
shift 3
[[ ! -e "$build_dir" ]]
mkdir -p "$results"
cmake -S "$source_dir" -B "$build_dir" -DCMAKE_BUILD_TYPE=Release -DENABLE_RTLSDR=ON -DENABLE_SOAPYSDR=OFF -DENABLE_OPENSSL=ON -DBUILD_TESTING=ON "$@" 2>&1 | tee "$results/configure.log"
grep -q 'RTL-SDR device input will be compiled' "$results/configure.log"
grep -q 'libusb-1.0 error messages are available' "$results/configure.log"
cmake --build "$build_dir" --parallel "${JOBS:-4}" > "$results/build.log" 2>&1
ctest --test-dir "$build_dir" --output-on-failure | tee "$results/ctest.log"
grep -q "100% tests passed, 0 tests failed out of 33" "$results/ctest.log"
bin="$build_dir/src/rtl_433"
"$bin" -V > "$results/version.txt" 2>&1
grep -q 'RTL-SDR' "$results/version.txt"
ldd "$bin" | tee "$results/linked-libs.txt"
grep -q 'librtlsdr.so' "$results/linked-libs.txt"
grep -q 'libusb-1.0.so' "$results/linked-libs.txt"
! grep -q 'not found' "$results/linked-libs.txt"
"$bin" -R help > "$results/protocol-list.txt" 2>&1
python3 "$(dirname "$0")/select_protocol.py" "$results/protocol-list.txt"
