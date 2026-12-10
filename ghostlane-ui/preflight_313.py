#!/usr/bin/env python3
"""Source-only 313 preflight. Use an already generated 312 app tree or patched
312 native tree. No Gradle/Cargo, no network, no CI trigger. Apply to a disposable
worktree; failed assertions deliberately prevent subsequent compilation.
"""
from pathlib import Path
import ast, hashlib, re, subprocess, sys
import xml.etree.ElementTree as ET
base=Path(__file__).resolve().parent
if sys.flags.optimize:
    raise SystemExit("313 preflight requires Python assertions enabled")
ui="sharedUI/src/commonMain/kotlin/org/olcbox/app/ui/"
android="sharedUI/src/androidMain/kotlin/org/olcbox/app/ui/activities/"
cr="sharedUI/src/commonMain/composeResources/"
app_steps=["pixel3567/prepare_pill_buttons.py","pixel3568/prepare_tonal_rayless_ui.py","pixel3570/prepare_borderless_settings.py","pixel3571/prepare_lime_choice_indicator.py","pixel3572/prepare_routing_copy.py","pixel3574/prepare_background_power.py","pixel3575/prepare_same_network_retry_guard.py","pixel3576/prepare_room_retry_throttle.py"]
native_steps=["pixel3562/prepare_direct_rule_allocations.py","pixel3563/prepare_dns_name_scratch.py","pixel3564/prepare_peer_arrival_notify.py","pixel3565/prepare_hello_resend_deadline.py","pixel3566/prepare_hello_parallel_resend.py","pixel3569/prepare_hello_deadline_reuse.py","pixel3573/prepare_dns_log_once.py","pixel3577/prepare_plane_read_admission.py","pixel3578/prepare_empty_kcp_flush.py","pixel3579/prepare_smux_nop_wake.py","pixel3580/prepare_fwd_read_cursor.py","pixel3581/prepare_udp_deferred_host.py","pixel3582/prepare_udp_gather_cursor.py","pixel3583/prepare_udp_wait_futures.py","pixel3584/prepare_udp_sweep_idle.py","pixel3585/prepare_udp_sweep_disarm.py","pixel3586/prepare_single_vp9_rtp.py","pixel3587/prepare_rtp_gauge_write_gate.py"]
app_allowed=set([
    "sharedUI/src/androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt",
    "sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/rooms/OlcrtcRoomKeeper.kt",
    "sharedUI/src/commonMain/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelector.kt",
    "sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/rooms/OlcrtcRoomKeeperTest.kt",
    "sharedUI/src/commonTest/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelectorTest.kt",
    android+"AndroidMainScreen.kt",android+"AndroidAppSettingsSheets.kt",
    ui+"components/RoutingSettingsScreen.kt",ui+"theme/ObhodusColors.kt",
    ui+"features/home/HomeScreenContent.kt",ui+"features/home/ObhodusArtwork.kt",
    ui+"features/home/components/AddConfigurationSheet.kt",
    ui+"components/kit/Pk.kt",ui+"components/kit/PkSheet.kt",
    ui+"components/kit/PkChrome.kt",ui+"components/VpnDisclosureScreen.kt",
    ui+"features/home/components/LocationSelection.kt",
    *[cr+q+"/strings.xml" for q in ["values","values-ru","values-zh","values-fa"]],
    *[cr+"drawable/"+n+".xml" for n in ["obhodus_setup_art","obhodus_pdf_cat_avatar","obhodus_disconnected"]],
    *[cr+"drawable/obhodus_menu_"+n+d+".xml" for n in ["routes","apps","notifications","updates"] for d in ["","_dark"]],
    *["androidApp/src/main/res/drawable/"+n+".xml" for n in ["vpnflow_launcher","vpnflow_launcher_fg","obhodus_monochrome","vpnflow_qs_tile"]],
])
native_allowed=set(["olc/olc-client/src/"+n+".rs" for n in ["direct","dns","vp8link","hello","udp"]]+["olc/olc-vp8channel/src/transport.rs","olc/olc-vp8channel/src/rtp.rs","olc/olc-vp8channel/src/rtp_reader.rs","olc/olc-mtslink/src/session.rs","olc/olc-kcp/src/kcp.rs","olc/olc-smux/src/state.rs","olc/olc-smux/src/driver.rs"])
# Single ordered source manifest for future app/native build integration.
# Native identity must be combined with the verified 312 base identity.
def manifest(kind):
    steps = app_steps if kind == "app" else native_steps
    files = [Path(__file__).name, *steps]
    if kind == "app":
        files += ["pixel3568/icons/obhodus_menu_"+n+d+".svg"
                  for n in ("routes","apps","notifications","updates") for d in ("","_dark")]
    entries = []
    for name in files:
        data = (base/name).read_bytes()
        entries.append((name, hashlib.sha256(data).hexdigest()))
    digest = hashlib.sha256("".join(name+"\0"+sha+"\n" for name,sha in entries).encode()).hexdigest()
    return digest, entries

native_test_names=["pixel3562_rule_parser_preserves_virtual_lines_and_errors","pixel3563_question_stack_parser_matches_original","pixel3564_first_peer_frame_wakes_all_waiters_without_poll_delay","pixel3565_stalled_resend_obeys_race_deadline_and_cancellation","pixel3566_ready_welcome_wins_while_replacement_syn_is_stalled","pixel3573_direct_dns_announcement_is_once_under_contention","pixel3577_nonpayload_frames_do_not_wake_plane_readers","pixel3578_empty_full_flush_matches_reference_and_resume","pixel3578_empty_flush_does_not_skip_ack_and_window_work","pixel3579_nop_does_not_self_wake_and_external_work_still_wakes","pixel3579_nop_order_matches_original_enqueue","pixel3580_fwd_cursor_preserves_frames_and_partial_suffix","pixel3580_fwd_cursor_keeps_malformed_header_error","pixel3581_host_materialization_matches_original_on_partial_and_invalid_frames","pixel3582_gather_cursor_matches_reference_short_writes_and_failures","pixel3583_udp_wait_preserves_fast_ready_deadline_and_cancel","pixel3584_empty_flow_table_wakes_on_first_flow_and_drop","pixel3585_sweep_clock_idle_resume_phase_and_no_stale_timer","pixel3586_single_vp9_rtp_matches_collecting_path_and_refused_write","pixel3587_held_gauge_tracks_changes_and_overlapping_guards"]
if sys.argv[1:] == ["--native-test-names"]:
    print("\n".join(native_test_names))
    raise SystemExit(0)

if sys.argv[1:] == ["--manifest"]:
    for kind in ("app","native"):
        digest, entries = manifest(kind)
        print("OBHODUS_313_MANIFEST", kind, digest)
        for name, sha in entries:
            print(sha, name)
    raise SystemExit(0)

mode, root_arg=sys.argv[1:]
if mode not in ("app","native"):
    raise SystemExit("Expected app or native")
root=Path(root_arg).resolve()
source_digest, _ = manifest(mode)
steps=app_steps if mode=="app" else native_steps
allowed=app_allowed if mode=="app" else native_allowed
def snap():
    # The native tree may contain a restored, multi-GB Cargo target cache.
    # Hash tracked and nonignored untracked source files, not build outputs.
    names = subprocess.check_output(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    ).decode().split("\0")
    return {name: hashlib.sha256((root/name).read_bytes()).digest()
            for name in set(names) if name and (root/name).is_file()}
before=snap()
for step in steps:
    p=base/step
    ast.parse(p.read_text(),filename=str(p))
    subprocess.run([sys.executable,str(p),str(root)],check=True)
after=snap()
changed={p for p in before.keys()|after.keys() if before.get(p)!=after.get(p)}
assert changed and changed<=allowed, sorted(changed-allowed)
assert all(p in after for p in changed), "unexpected deleted files"
if mode=="app":
    # Default catalog and selected locales. Validate only the keys actually
    # referenced by touched UI, not historical unused translated resources.
    resources=root/cr
    default={}
    for p in (resources/"values").glob("*.xml"):
        v=ET.parse(p).getroot()
        for node in v:
            if node.tag in ("string","plurals","string-array"):
                key=(node.tag,node.get("name"))
                assert key not in default,(p,key)
                default[key]=node
    for q in ["values-ru","values-zh","values-fa"]:
        loc={}
        for p in (resources/q).glob("*.xml"):
            for node in ET.parse(p).getroot():
                if node.tag in ("string","plurals","string-array"):
                    key=(node.tag,node.get("name"))
                    assert key not in loc,(p,key)
                    loc[key]=node
        for name in ("split_no_list_needed","split_every_app_uses","obhodus_pdf_connection","obhodus_pdf_close","obhodus_pdf_replace_server"):
            key=("string",name)
            assert key in loc and (loc[key].text or "").strip(),(q,name)
    for name in sorted(changed):
        p=root/name
        if p.suffix==".xml":
            ET.parse(p)
        if p.suffix!=".kt": continue
        s=p.read_text()
        imports=re.findall(r"(?m)^import (.*)$",s)
        assert len(imports)==len(set(imports)),name
        for kind,key in re.findall(r"\bRes\.(string|plurals|drawable)\.([A-Za-z0-9_]+)",s):
            if kind=="drawable":
                assert any(f.stem==key for d in resources.glob("drawable*") for f in d.iterdir() if f.is_file()),(name,kind,key)
            else:
                assert (kind,key) in default,(name,kind,key)
    # Ensure the background-power candidates actually reach the generated tree.
    vpn="sharedUI/src/"
    service=(root/(vpn+"androidMain/kotlin/org/olcbox/app/vpn/service/OlcboxVpnService.kt")).read_text()
    rooms=(root/(vpn+"commonMain/kotlin/org/olcbox/app/vpn/rooms/OlcrtcRoomKeeper.kt")).read_text()
    selector=(root/(vpn+"commonMain/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelector.kt")).read_text()
    rooms_test=(root/(vpn+"commonTest/kotlin/org/olcbox/app/vpn/rooms/OlcrtcRoomKeeperTest.kt")).read_text()
    selector_test=(root/(vpn+"commonTest/kotlin/org/olcbox/app/vpn/UpstreamNetworkSelectorTest.kt")).read_text()
    assert service.count("UpstreamNetworkSelector.shouldRetrySameNetwork(")==1
    assert service.count("retryScheduled = recoveryJob?.isActive == true")==1
    assert service.count("Log.i(\"VPNFlowPower\"")==1
    assert rooms.count("nextRetryMs = (delayMs * 2).coerceAtMost(PERIODIC_MS)")==1
    assert selector.count("fun shouldRetrySameNetwork(")==1
    for name in ("pixel3574RepeatedFailuresBackOffForSixHours","pixel3574SuccessRestoresFastRetryAndCancelsOldTimer","pixel3574ArmedPeriodicRefreshRemainsAvailableDuringBackoff"):
        assert rooms_test.count("fun "+name+"(")==1,name
    assert selector_test.count("fun pixel3575SameNetworkCallbacksRespectPendingRecovery(")==1
    assert rooms_test.count("fun pixel3576RetryDuringFetchDoesNotEraseThrottle(")==1
    assert "e.force" not in rooms and 'Event.Refresh("retry", force = true)' not in rooms
    sheet=(root/(android+"AndroidAppSettingsSheets.kt")).read_text()
    assert "stringResource(Res.string.obhodus_pdf_parameters)" not in sheet
    assert "stringResource(Res.string.split_no_list_needed) + " not in sheet
    assert "ObhodusChoiceIndicator(selected = selected, enabled = enabled)" in sheet
    assert "Modifier.padding(start = 56.dp)" in sheet
    assert (root/(ui+"features/home/ObhodusArtwork.kt")).read_text().count("rayVisibility")==0
    # Verify the exact approved vector bytes, not just filenames. The 3568
    # script contains the immutable generated vector tuples.
    icon_source=ast.parse((base/"pixel3568/prepare_tonal_rayless_ui.py").read_text())
    icons={}
    for node in ast.walk(icon_source):
        if isinstance(node, ast.Tuple) and len(node.elts)==2 and all(isinstance(e, ast.Constant) and isinstance(e.value,str) for e in node.elts):
            name, content=(e.value for e in node.elts)
            if name.startswith(cr+"drawable/obhodus_menu_") and name.endswith(".xml"):
                assert name not in icons,name
                icons[name]=content
    expected_icons={cr+"drawable/obhodus_menu_"+n+d+".xml" for n in ("routes","apps","notifications","updates") for d in ("","_dark")}
    assert set(icons)==expected_icons, sorted(expected_icons-set(icons))
    for name, content in icons.items():
        assert (root/name).read_bytes()==content.encode(),name
        assert "Res.drawable."+Path(name).stem in sheet,name
else:
    expected=native_test_names
    transport=(root/"olc/olc-vp8channel/src/transport.rs").read_text()
    assert transport.count("let (verdict, reconnect, peer_arrived, data_readable, control_readable) =")==1
    assert transport.count("let data_readable = matches!(v, Inbound::Data) && c.data.readable();")==1
    assert transport.count("let control_readable = matches!(v, Inbound::Control) && c.control.readable();")==1
    kcp=(root/"olc/olc-kcp/src/kcp.rs").read_text()
    assert kcp.count("if flush_type == FlushType::Full && self.nocwnd != 0 && !self.needs_timed_flush()")==1
    assert kcp.count("fn flush_inner<F: FnMut(&[u8])>(")==1
    smux_state=(root/"olc/olc-smux/src/state.rs").read_text()
    smux_driver=(root/"olc/olc-smux/src/driver.rs").read_text()
    assert smux_state.count("self.push_rr_inner(NOP_SLOT, false);")==1
    assert smux_state.count("self.push_rr_inner(idx, true);")==1
    assert smux_driver.count("st.queue_nop_from_driver();")==1
    udp=(root/"olc/olc-client/src/udp.rs").read_text()
    assert udp.count("match decode_fwd_frame(&buf[consumed..]) {")==1
    assert udp.count("compact_fwd_read_buffer(&mut buf, &mut consumed);")==1
    assert udp.count("host: host.into_bytes(),")==2
    assert udp.count("enum ParsedHost<")==1
    assert udp.count("slices[first].advance(wrote);")==1
    assert udp.count("fn write_frames_reference<")==1
    assert udp.count("let mut deadline_timer = std::pin::pin!(tokio::time::sleep_until(deadline));")==1
    assert udp.count("let mut cancelled = std::pin::pin!(assoc.cancelled());")==1
    assert udp.count("self.notify_first_flow(&t);")==1
    assert udp.count("self.flows.notify_first_flow(&t);")==1
    assert udp.count("clock.observe(active, Instant::now());")==1
    assert udp.count("if was_active && t.by_id.is_empty() && t.direct.is_empty() {")==1
    assert udp.count("self.tick = None;")==1
    rtp=(root/"olc/olc-vp8channel/src/rtp.rs").read_text()
    mts=(root/"olc/olc-mtslink/src/session.rs").read_text()
    assert rtp.count("pub fn try_packetize_single_vp9(")==1
    assert mts.count("next.try_packetize_single_vp9(sample, self.frame_ns)")==1
    assert mts.count("if nonempty && written == Some(0) {")==1
    rtp_reader=(root/"olc/olc-vp8channel/src/rtp_reader.rs").read_text()
    assert rtp_reader.count("if self.0.load(Ordering::Relaxed) != bytes {")==1
    assert rtp.count("assert_eq!(single.is_some(), eligible);")==1
    combined="\n".join((root/p).read_text() for p in changed)
    for name in expected:
        assert combined.count("fn "+name+"(")==1,name
print("OBHODUS_313_SOURCE_PREFLIGHT PASS",mode,len(changed),source_digest)
for p in sorted(changed): print(p)
