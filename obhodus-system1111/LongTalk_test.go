//go:build olcrtc_interop

// Additional offline scenario for the version-pinned loopback Go fixture.
package ktalkfake

import (
	"testing"
	"time"
)

func TestRustKtalkAuditResumeAndGap(t *testing.T) {
	c := newCarrying(t, nil)
	start := time.Now()
	// Keep the fixture's hard four-minute process lifetime. No extra keepalives.
	for i := 0; i < 4; i++ {
		if i != 0 {
			time.Sleep(40 * time.Second)
		}
		if err := c.origin.pull(c.socks, 15*time.Second); err != nil {
			t.Fatalf("pull failed at burst %d", i)
		}
		if err := c.origin.push(c.socks, 15*time.Second); err != nil {
			t.Fatalf("push failed at burst %d", i)
		}
		st := c.room.State()
		if st.Joins != 2 || st.Hellos != 2 || st.Dropped != 0 || c.client.count(gapLine) != 0 {
			t.Fatalf("unexpected recovery before loss in burst %d", i)
		}
	}
	t.Logf("AUDIT_TALK bursts=4 pause_s=40 elapsed_ms=%d spontaneous_rejoins=0", time.Since(start).Milliseconds())
	c.room.DropNextToClient()
	_ = c.origin.pull(c.socks, 45*time.Second)
	within(t, 30*time.Second, "one gap", func() bool { return c.client.count(gapLine) == 1 })
	recovery := time.Now()
	c.origin.pullSoon(t, c.socks, 60*time.Second)
	if c.room.State().Dropped != 1 || c.client.count(gapLine) != 1 {
		t.Fatal("expected exactly one drop and one gap")
	}
	if err := c.origin.push(c.socks, 15*time.Second); err != nil {
		t.Fatal("upload did not recover")
	}
	t.Logf("AUDIT_TALK recovered_pull_push=1 gaps=1 after_observation_ms=%d", time.Since(recovery).Milliseconds())
}
