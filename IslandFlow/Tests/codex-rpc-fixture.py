#!/usr/bin/python3
import sys,json
assert sys.argv[1:] == ["app-server","--listen","stdio://"]
for method in ("initialize","initialized","account/rateLimits/read"):
    request=json.loads(sys.stdin.readline())
    assert request["method"]==method
    if method=="initialize":
        assert request["id"]==1 and request["params"]["clientInfo"]["name"]=="island_flow"
        print(json.dumps({"id":1,"result":{}}),flush=True)
    elif method=="initialized":
        assert "id" not in request
    else:
        assert request["id"]==2 and request["params"] is None
        print(json.dumps({"id":2,"result":{"accountId":"synthetic-not-for-display","rateLimitsByLimitId":{"codex":{"limitId":"codex","primary":{"usedPercent":30,"windowDurationMins":300,"resetsAt":2000000000},"secondary":{"usedPercent":60,"windowDurationMins":10080,"resetsAt":2000000001}}},"rateLimits":{"limitId":"other","primary":{"usedPercent":0}}}}),flush=True)
        break
