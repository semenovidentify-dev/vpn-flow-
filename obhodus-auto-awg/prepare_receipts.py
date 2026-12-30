from pathlib import Path
import os,re
p=Path('obhodus-ui117/finalize117.py');s=p.read_text();version=os.environ['RC_VERSION_NAME'];code=int(os.environ['RC_VERSION_CODE'])
assert re.fullmatch(r'1\.1\.[0-9]{1,6}',version) and 105000<=code<=109999
a="base='fa2894e7fedb0e60accf1326e76b8f5846b13b95';version='1.1.7';code=101031"
b=f"base='173f400c26a28055f7625ff3c2bed02d4be2dc7d';version={version!r};code={code}"
assert s.count(a)==1;s=s.replace(a,b)
a="('1.1.7',101031)]";assert s.count(a)==1;s=s.replace(a,f"({version!r},{code})]")
a="p.with_name('work117_receipt.py').write_text(source)";b="""source=source.replace("'no_new_native_build':True","'no_new_native_build':False").replace("os.environ['GITHUB_SHA']","os.environ['APPROVED_APP_SOURCE']")
p.with_name('work_auto_receipt.py').write_text(source)"""
assert s.count(a)==1;s=s.replace(a,b)
p.with_name('finalize_auto.py').write_text(s)
