from pathlib import Path
import os,re
p=Path('obhodus-ui116/finalize116.py');s=p.read_text();version=os.environ['RC_VERSION_NAME'];code=int(os.environ['RC_VERSION_CODE'])
assert re.fullmatch(r'1\.1\.[0-9]{1,6}',version) and 105000<=code<=109999
a="base='179dc810c05bfc06162dadc01e82d38f48a0a5b6';version='1.1.6';code=101029"
b=f"base='fa2894e7fedb0e60accf1326e76b8f5846b13b95';version={version!r};code={code}"
assert s.count(a)==1;s=s.replace(a,b)
a="('1.1.6',101029)]";assert s.count(a)==1;s=s.replace(a,f"({version!r},{code})]")
a="p.with_name('work116_receipt.py').write_text(source)";b="""source=source.replace("'no_new_native_build':True","'no_new_native_build':False").replace("os.environ['GITHUB_SHA']","os.environ['APPROVED_APP_SOURCE']")
p.with_name('work_auto_receipt.py').write_text(source)"""
assert s.count(a)==1;s=s.replace(a,b)
p.with_name('finalize_auto.py').write_text(s)
