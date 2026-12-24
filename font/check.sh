#!/bin/sh
cd "$(dirname "$0")" || exit 1
failed=0
join() { for p in "$@"; do wait "$p" || failed=1; done; }
[ "$(uname)" = Darwin ] && mac=1 || mac=
if [ $mac ]; then
  swiftc -O -suppress-warnings shot.swift -o ../dist/shot & a=$!
  swiftc -O -suppress-warnings native.swift -o ../dist/native & b=$!
  join $a $b
  [ $failed = 0 ] || { echo "could not compile the render tools"; exit 1; }
fi
uv run -q verify.py "$@" & a=$!
uv run -q verify_letters.py & b=$!
c= d=
if [ $mac ]; then
  ../dist/native ../dist/BibleFont.otf ../dist/native.png > ../dist/native.txt & c=$!
  ../dist/shot specimen.html ../dist/webkit.png & d=$!
else echo "not on macOS, so CoreText and WebKit are not checked"; fi
join $a $b $c $d
[ $failed = 0 ] && echo "all checks passed" || echo "a check failed"
exit $failed
