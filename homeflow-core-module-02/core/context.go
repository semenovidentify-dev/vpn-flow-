package core

import "sync"

// Context holds an opaque local referent, not raw speech or file names.
// Host advances only for settled user input. A new turn with invalidate=true
// clears the inherited target. Invalidating the current turn blocks all later
// confirmations for that turn. All targets must be revalidated.
type Referent struct {
	Kind, TargetID string
	Turn           uint64
}
type Context struct {
	mu        sync.Mutex
	turn      uint64
	last      Referent
	ambiguous bool
}

func (c *Context) Advance(turn uint64, invalidate bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if turn == 0 || turn < c.turn {
		return
	}
	if turn == c.turn {
		if invalidate {
			c.last = Referent{}
			c.ambiguous = true
		}
		return
	}
	c.turn = turn
	c.ambiguous = false
	if invalidate {
		c.last = Referent{}
	}
}
func (c *Context) Confirm(turn uint64, kind, id string, status Status) bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	if turn == 0 || turn != c.turn || status != Confirmed || !validCode(kind) || !validID(id) || c.ambiguous {
		return false
	}
	if c.last.Turn == turn && c.last.TargetID != "" && (c.last.Kind != kind || c.last.TargetID != id) {
		c.last = Referent{}
		c.ambiguous = true
		return false
	}
	c.last = Referent{kind, id, turn}
	return true
}
func (c *Context) Resolve(turn uint64, kind string) (Referent, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if turn != c.turn || turn == 0 || c.last.Turn != turn-1 || c.last.Kind != kind || c.last.TargetID == "" {
		return Referent{}, false
	}
	return c.last, true
}
