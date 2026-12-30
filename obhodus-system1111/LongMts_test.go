//go:build olcrtc_interop

// Extra run only, after the unchanged 60 s reference gate. The original
// five-minute deadline, post-idle pull and all thresholds remain in force.
package gate

import "time"

func init() {
	if quietAfterLoad != 60*time.Second {
		panic("unexpected baseline for S4")
	}
	quietAfterLoad = 240 * time.Second
}
