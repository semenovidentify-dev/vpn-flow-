from pathlib import Path
import os,re
p=Path('obhodus-ui1110/finalize1110.py');s=p.read_text();version=os.environ['RC_VERSION_NAME'];code=int(os.environ['RC_VERSION_CODE'])
assert re.fullmatch(r'1\.1\.[0-9]{1,6}',version) and 105000<=code<=109999
a="base='d1706251a16e051c4246f461dfef190ef9a638b1';version='1.1.10';code=101037"
b=f"base='1a1bea9314252f3f200851561076be3ce4f80ad6';version={version!r};code={code}"
assert s.count(a)==1;s=s.replace(a,b)
a="('1.1.10',101037)]";assert s.count(a)==1;s=s.replace(a,f"({version!r},{code})]")
a="p.with_name('work1110_receipt.py').write_text(source)";b="""source=source.replace("'no_new_native_build':True","'no_new_native_build':False").replace("os.environ['GITHUB_SHA']","os.environ['APPROVED_APP_SOURCE']")
p.with_name('work_auto_receipt.py').write_text(source)"""
assert s.count(a)==1;s=s.replace(a,b)
p.with_name('finalize_auto.py').write_text(s)
