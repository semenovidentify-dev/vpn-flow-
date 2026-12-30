//go:build olcrtc_interop

// Diagnostic repetition, in a separate run. Keep every gate, its original
// result, sampler marks and time budget. Additional failed transfers fail too.
package gate

import (
	"context"
	"fmt"
)

func init() {
	registryMu.Lock()
	defer registryMu.Unlock()
	for i := range registry {
		id := registry[i].ID
		if id != "S1" && id != "S2" {
			continue
		}
		run := registry[i].Run
		registry[i].Run = func(ctx context.Context, env *Env) (Metrics, error) {
			m, err := run(ctx, env)
			if err != nil {
				return m, err
			}
			for j := 0; j < 12; j++ {
				switch {
				case id == "S1":
					b := ConnectBurst(ctx, env.HTTP, env.Load.Small, burstConcurrent, burstSequential)
					if b.OK != 48 || b.Total != 48 {
						return m, fmt.Errorf("incomplete connect burst %d", j)
					}
					fmt.Printf("REPEAT1111 connect index=%d p95_ms=%.3f\n", j, float64(b.P95.Microseconds())/1000)
				case id == "S2" && env.Pair.Provider == providerKtalk:
					o, top := underLoad(ctx, env, "repeat pull", pullsInFlight, func(ctx context.Context) (int64, error) {
						return Pull(ctx, env.HTTP, env.Load.Big, env.Load.BigBytes)
					})
					if o.OK != pullsInFlight || o.Total != pullsInFlight || top.OK != top.Total || o.Bytes <= 0 {
						return m, fmt.Errorf("incomplete download batch %d", j)
					}
					fmt.Printf("REPEAT1111 download index=%d bps=%.0f bytes=%d\n", j, bps(o.Bytes, o.Took), o.Bytes)
				}
			}
			return m, nil
		}
	}
}
