//go:build olcrtc_interop

// Independent, offline repeatability probe. Use new peers, room, TCP phase,
// client and sampler each time. Stock S0 + S1 use the original Local verdict.
// No edits to the normal S0-S7 gates or the Android application.
package gate

import (
	"crypto/rand"
	"encoding/hex"
	"fmt"
	"log"
	"os"
	"testing"

	"github.com/openlibrecommunity/olcrtc/internal/engine/jitsifake"
	"github.com/openlibrecommunity/olcrtc/internal/engine/ktalkfake"
	"github.com/openlibrecommunity/olcrtc/internal/engine/mtslinkfake"
)

func TestFreshRTC1111(t *testing.T) {
	root := moduleRoot(t)
	builder := &InteropTarget{root: root, work: t.TempDir()}
	// Balanced adjacent pairs, alternating which client goes first.
	for i := 0; i < 24; i++ {
		v := []string{"before", "after", "after", "before", "after", "before", "before", "after"}[i%8]
		t.Run(fmt.Sprintf("%02d-%s", i, v), func(t *testing.T) {
			ctx := runContext(t)
			capture := StartCapture()
			defer capture.Stop()
			base := log.Writer()
			defer log.SetOutput(base)
			var target Target
			var watch *mtsLogWatch
			cl := rustClient{bin: os.Getenv("AUDIT_ENGINE_" + v), start: startBudget, stop: stopBudget}
			switch *gateTargetName {
			case targetMTSFake:
				h, err := mtslinkfake.Start()
				if err != nil {
					t.Fatal("local SFU")
				}
				t.Cleanup(h.Close)
				watch = newMTSLogWatch(base)
				log.SetOutput(watch)
				m := &MTSFakeTarget{builder: builder, hub: h, origin: startOrigin(t), watch: watch, rooms: make(map[string]*mtsRoom)}
				target = m
				cl.extra = func(cfg *rustConfig) {
					g, ok := m.guest(cfg.URL, rustFlavour)
					if !ok {
						return
					}
					cfg.URL, cfg.Engine, cfg.Token = g.URL, engineMTSLink, g.Token
					cfg.IceLocalIP, cfg.Debug = "127.0.0.1", true
					cfg.EngineExtra = map[string]string{"gateway": g.Gateway, "conferenceId": g.Conference, "ice": *gateMTSICE}
				}
				defer func() {
					if len(m.ended) != 1 || len(mtsRoomFailures(m.ended[0].state, *gateMTSICE)) != 0 {
						t.Error("unexpected MTS room state")
					}
				}()
			case targetKtalkFake:
				h, err := jitsifake.Start()
				if err != nil {
					t.Fatal("local bridge")
				}
				t.Cleanup(h.Close)
				f := ktalkfake.NewFront(h)
				t.Setenv(ktalkFakeAPIEnv, f.Base())
				t.Setenv(ktalkFakeTLSEnv, f.TLSBase())
				w := newKtalkWatch(base)
				log.SetOutput(w)
				watch = w.jitsiWatch.mtsLogWatch
				for range 80 {
					var b [8]byte
					_, _ = rand.Read(b[:])
					user := hex.EncodeToString(b[:])
					h.FixJID(user)
					w.know(user)
				}
				local, err := NewLocalTarget(LocalOptions{
					ModuleRoot: root, WorkDir: t.TempDir(), Providers: []string{providerKtalk}, Transports: []string{transportData},
					KTalkRooms: []string{ktalkfake.Link}, DNS: defaultDNS, Origin: startOrigin(t),
				})
				if err != nil {
					t.Fatal("local target")
				}
				target = &ktalkFakeTarget{LocalTarget: local, builder: builder, front: f, watch: w}
				cl.extra = func(cfg *rustConfig) {
					cfg.Provider = providerKtalk
					cfg.IceLocalIP, cfg.Debug = "127.0.0.1", true
					cfg.ProviderBase = f.Base()
					cfg.EngineExtra = map[string]string{"ws_url": f.WSURL()}
				}
				defer func() {
					a, _ := w.named(rustFlavour)
					b, _ := w.stanzas(rustFlavour)
					if a+b != 0 {
						t.Error("Talk log hygiene")
					}
				}()
			default:
				t.Fatal("unknown fake")
			}
			defer func() {
				lines, leaks, _, _ := watch.seen(rustFlavour)
				if lines == 0 || leaks != 0 {
					t.Error("client log hygiene")
				}
			}()
			client := mtsWatched{watch: watch, Client: cl}
			rec := NewRecorder(Report{Target: target.Name(), Runner: runnerName()})
			dir := t.TempDir()
			o := prepared(Options{Target: target, Clients: []Client{client}, Thresholds: Local, Capture: capture, Dir: dir, Recorder: rec})
			pair := target.Pairs()[0]
			ep, stop, err := openPair(ctx, o, pair, dir)
			if err != nil {
				t.Fatal("start peer")
			}
			defer stop()
			sampler := baselineSampler(dir, client.Name(), o.Logf)
			defer sampler.Stop()
			env := newEnv(o, pair, client, ep, dir, sampler)
			tun, err := startClient(ctx, o, env)
			if err != nil {
				t.Fatal("start client")
			}
			defer tun.Stop()
			var times [4]float64
			for r := -1; r < len(times); r++ {
				env.Log = capture.Begin()
				cell := Scenario{ID: "S1", Name: "idle burst", Run: runS1}
				if r < 0 {
					cell = Scenario{ID: "S0", Name: "start and transfer", Run: runS0}
				}
				metrics, failures, _ := RunCell(ctx, env, cell)
				if len(failures) > 0 {
					t.Fatalf("local verdict %s", cell.ID)
				}
				if r >= 0 {
					if metrics[MetricConnectOK] != 48 || metrics[MetricConnectTotal] != 48 {
						t.Fatal("incomplete burst")
					}
					times[r] = metrics[MetricConnectP95Ms]
				}
			}
			t.Logf("FRESH1111 carrier=%s n=%d variant=%s handshake_us=%d first_ms=%.0f warm_ms=%.0f,%.0f,%.0f",
				pair.Provider, i, v, env.handshake.Microseconds(), times[0], times[1], times[2], times[3])
		})
	}
}
