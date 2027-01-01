// One-off, independently consented Apple Events source, for the empty hosted CI profile only.
import AppKit
import Darwin
let root=Bundle.main.bundleURL.deletingLastPathComponent().path
guard root=="/Users/runner/work/_temp",CommandLine.arguments.dropFirst().first=="hosted-CI-only", FileManager.default.fileExists(atPath:root+"/Island-1.m4a"),FileManager.default.fileExists(atPath:root+"/Island-2.m4a") else{exit(2)}
func report(_ line:String){try? line.write(toFile:root+"/fixture-log.txt",atomically:true,encoding:.utf8)}
let app=NSApplication.shared
app.setActivationPolicy(.accessory)
app.finishLaunching()
let script=NSAppleScript(source:"""
set firstFile to POSIX file "\(root)/Island-1.m4a"
set secondFile to POSIX file "\(root)/Island-2.m4a"
tell application id "com.apple.Music"
  with timeout of 30 seconds
    set q to make new user playlist with properties {name:"Two local CI tracks"}
    if (count of tracks of library playlist 1) < 2 then
      if not (exists (some file track of library playlist 1 whose name is "Island Flow · 01")) then add (firstFile as alias) to library playlist 1
      if not (exists (some file track of library playlist 1 whose name is "Island Flow · 02")) then add (secondFile as alias) to library playlist 1
    end if
    delay 2
    set itemsInLibrary to count of tracks of library playlist 1
    if itemsInLibrary < 2 then error "Local library track count " & (itemsInLibrary as text)
    set foundTracks to (every file track of library playlist 1 whose artist is "Локальная запись")
    if (count of foundTracks) is not 2 then error "Unexpected local test track count " & ((count of foundTracks) as text)
    repeat with v in foundTracks
      duplicate v to q
    end repeat
    delay 1
    set cnt to count of tracks of q
    if cnt is not 2 then error "Queue track count " & (cnt as text)
    play q
    delay 1
    return (cnt as text) & " tracks, first: " & (name of current track)
  end timeout
end tell
""")!
var error:NSDictionary?
let reply=script.executeAndReturnError(&error)
if let error {report(error.description);exit(3)}
report(reply.stringValue ?? "no reply")
