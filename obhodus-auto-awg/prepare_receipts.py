from pathlib import Path
import os,re
p=Path('obhodus-cta114/finalize114.py');s=p.read_text();version=os.environ['RC_VERSION_NAME'];code=int(os.environ['RC_VERSION_CODE'])
assert re.fullmatch(r'1\.1\.[0-9]{1,6}',version) and 105000<=code<=109999
a="base='010f640d0fd75d0c803963db424fbe3e5c563688';version='1.1.4';code=101025"
b=f"base='2608ce198647c3f7260b53d1884761e8cabc02bc';version={version!r};code={code}"
assert s.count(a)==1;s=s.replace(a,b)
a="('1.1.4',101025)]";assert s.count(a)==1;s=s.replace(a,f"({version!r},{code})]")
a="p.with_name('work114_receipt.py').write_text(source)";b="""source=source.replace("'no_new_native_build':True","'no_new_native_build':False").replace("os.environ['GITHUB_SHA']","os.environ['APPROVED_APP_SOURCE']")
p.with_name('work_auto_receipt.py').write_text(source)"""
assert s.count(a)==1;s=s.replace(a,b)
p.with_name('finalize_auto.py').write_text(s)
