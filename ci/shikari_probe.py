import json, urllib.request
url="https://shikari.do/api/sr-demo?category%5B%5D=27&limit=1"
req=urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"SalesFlow/0.5 CI"})
with urllib.request.urlopen(req,timeout=15) as response:
    data=json.load(response)
assert data.get("status")=="ok" and isinstance(data.get("result"),list)
print("Public demo API schema OK; count:",len(data["result"]))
for row in data["result"]:
    print("category_id:",row.get("category_id"),"category_name:",row.get("category_name"))
