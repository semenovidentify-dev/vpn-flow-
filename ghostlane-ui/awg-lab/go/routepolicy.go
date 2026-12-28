// SPDX-License-Identifier: Apache-2.0
package awglab

type Physical uint8
const (
 NoNetwork Physical=iota
 LTE
 WiFi
)
type Engine uint8
const (
 None Engine=iota
 RTC
 AWG
 YTLocal
 Hold
)
type YTState uint8
const (
 YTDisabled YTState=iota
 YTActive
 YTSuspended
 YTSplitUnverified
)

type Inputs struct {
 Network Physical
 ForeignVPN bool
 // Main RTC user intent; referenced only in the explicitly enabled mode.
 RTCEnabled bool
 LTEOnly bool
 // User selected a configured AWG Wi-Fi profile and enabled it.
 AWGSelected bool
 AWGReady bool
 YouTube bool
 // No automatic direct fallback on failure.
 SelectedEngineFailed bool
}
type Plan struct { Engine Engine; YT YTState }

// Choose expresses a requested owner only, not a connected badge.
// Android must verify physical network/generation/consent before start.
// One TUN owner; AWG and RTC are never started in parallel. The split YouTube
// path with AWG has NOT been implemented, so report suspended/unverified.
func Choose(i Inputs) Plan {
 yt:=YTDisabled
 if i.YouTube {yt=YTSuspended}
 if i.ForeignVPN || i.Network==NoNetwork {return Plan{None,yt}}
 if i.Network==WiFi && i.AWGSelected {
  if !i.AWGReady || i.SelectedEngineFailed{return Plan{Hold,yt}}
  if i.YouTube {yt=YTSplitUnverified}
  return Plan{AWG,yt}
 }
 if i.RTCEnabled && (i.Network==LTE || i.Network==WiFi&&!i.LTEOnly) {
  if i.SelectedEngineFailed{return Plan{Hold,yt}}
  return Plan{RTC,yt}
 }
 if i.Network==WiFi&&i.YouTube {
  if i.SelectedEngineFailed{return Plan{Hold,yt}}
  return Plan{YTLocal,YTActive}
 }
 return Plan{None,yt}
}
