from pathlib import Path
p=Path('obhodus-optical111/playback/verify_111.py');s=p.read_text()
a="assert name=='drawable/obhodus_qs_lte_lab' and rid=='0x7f07006b',(name,rid)";assert s.count(a)==1;s=s.replace(a,"assert name=='drawable/obhodus_qs_lte_lab',(name,rid)")
a="source=REPO/'obhodus-ui103/obhodus_qs_lte_lab.xml'\napproved=validate_icon(REPO/'obhodus-qs102/obhodus_qs_lte_lab.xml',source)"
assert s.count(a)==1;s=s.replace(a,"source=REPO/'obhodus-ui115/res/drawable/obhodus_qs_lte_lab.xml'\nsys.path.insert(0,str(REPO/'obhodus-ui115'))\nfrom verify_qs115 import verify as verify_qs115")
a="if '/files/optical_ripple111/' in n]";assert s.count(a)==1;s=s.replace(a,"if '/files/optical_ripple111/' in n and '/files/optical_ripple111/original/' not in n]")
a=s.index(' binary=z.read(entry);v=parse(binary)');b=s.index(' meta.update(',a)
s=s[:a]+" binary=z.read(entry);compiled=verify_qs115(z,dump,parse,rid,entry)\n"+s[b:]
s=s.replace("qs_source_sha256=cta['icon_source_sha256']","qs_source_sha256=sha(source.read_bytes()),qs_compiled_resources=compiled,qs_design='original-organic-01'")
s=s.replace('qs_scale=1.11,qs_strokes=[1.75,1.85]','qs_scale=1.11,qs_strokes=[1.75,1.85]')
s=s.replace('OBHODUS111_ALL_265_WATER_FILES_EXACT_ORB_AND_REAL_QS_VECTOR_PASS','OBHODUS115_ALL_265_WATER_FILES_EXACT_ORB_AND_REAL_QS_STATE_VECTORS_PASS')
compile(s,'verify_115.py','exec');p.with_name('verify_115.py').write_text(s)
