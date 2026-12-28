#!/usr/bin/env python3
from watch_official_awg import decision,BASE_TAG,BASE_COMMIT
other="a"*40
assert decision(BASE_TAG,BASE_COMMIT,BASE_TAG,BASE_COMMIT,1,1,False)==(False,1)
assert decision(BASE_TAG,BASE_COMMIT,"v3.1.20260813",other,1,2,False)==(False,1)
assert decision(BASE_TAG,BASE_COMMIT,"v3.1.20260815",other,1,2,True)==(False,3)
assert decision(BASE_TAG,BASE_COMMIT,"v3.1.20260815",other,5,2,False)==(True,6)
assert decision(BASE_TAG,BASE_COMMIT,"v3.1.20260815",other,1,10,False)==(True,11)
try:decision(BASE_TAG,BASE_COMMIT,BASE_TAG,other,1,2,False)
except ValueError:pass
else:raise AssertionError("moved official tag accepted")
try:decision(BASE_TAG,BASE_COMMIT,"arbitrary",other,1,2,False)
except ValueError:pass
else:raise AssertionError("nonofficial format accepted")
print("AWG_UPSTREAM_WATCH_MONOTONIC_DRY_RUN_AND_MOVED_TAG_MATRIX_PASS")
