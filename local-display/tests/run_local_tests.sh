#!/bin/sh
# Portable runner for the local-display host tests (Linux, macOS, Git Bash/MSYS).
# Builds each test with the same flags as CI. Uses $CXX if set, otherwise g++.
# Run from anywhere: sh local-display/tests/run_local_tests.sh
set -u
cd "$(dirname "$0")/.." || exit 2
CXX="${CXX:-g++}"
mkdir -p build/tests
failed=0
for t in local_sensor_test device_logic_test; do
  if "$CXX" -std=c++11 -Wall -Wextra -Werror "tests/$t.cpp" -o "build/tests/$t" && "./build/tests/$t"; then
    :
  else
    echo "FAILED: $t"
    failed=1
  fi
done
exit $failed
