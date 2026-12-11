"""Only on a real macOS CI runner: test the extracted .app, not source."""
import pathlib,subprocess,tempfile,sys
archive=pathlib.Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d)
    subprocess.run(["ditto","-x","-k",str(archive),str(p)],check=True)
    app=p/"Sales Flow Web Test.app"
    binary=app/"Contents/MacOS/SalesFlowWebTest"
    subprocess.run(["codesign","--verify","--deep","--strict",str(app)],check=True)
    report=p/"direct.txt"
    subprocess.run([str(binary),"--selftest",str(report)],check=True,timeout=40)
    assert report.read_text()=="PASS\n"
    report=p/"launchservices.txt"
    subprocess.run(["open","-n","-W",str(app),"--args","--selftest",str(report)],check=True,timeout=45)
    assert report.read_text()=="PASS\n"
    print("PASS: extracted native-host app, WKWebView synthetic hidden/visible marker, LaunchServices")
