#!/bin/bash
# One walk on the phone that's running: walk.sh Try, Front, Photos or Pay. Notes and pictures land in out/.
mkdir -p out; uptime
xcodebuild test-without-building -project iphone.xcodeproj -scheme walk -destination "platform=iOS Simulator,id=$UDID" -derivedDataPath .dd -parallel-testing-enabled NO -only-testing:walk/Walk/test$1 > out/$1.log 2>&1 && ok=1
cut -c1-300 "out/$(echo "$1" | tr A-Z a-z).txt" 2>/dev/null; uptime
[ -n "$ok" ] || { grep -v '^ *t = ' "out/$1.log" | tail -25; exit 1; }
