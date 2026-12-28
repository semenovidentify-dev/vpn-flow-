// SPDX-License-Identifier: Apache-2.0
package gonet

import (
	"os"
	"runtime"
	"sync"
	"testing"
	"testing/synctest"
	"time"
)

func state(t *testing.T, ch <-chan struct{}, want bool) {
	t.Helper()
	select {
	case <-ch:
		if !want { t.Fatal("deadline fired early") }
	default:
		if want { t.Fatal("deadline did not fire") }
	}
}

func TestProofSemantics(t *testing.T) {
	synctest.Test(t, func(t *testing.T) {
		var d deadlineTimer
		d.init()
		original := d.readCancel()
		d.SetReadDeadline(time.Now().Add(time.Second))
		first := d.readTimer
		time.Sleep(500 * time.Millisecond)
		d.SetReadDeadline(time.Now().Add(2 * time.Second))
		if (first == d.readTimer) != (os.Getenv("VARIANT") == "reuse") {
			t.Fatal("wrong implementation under test")
		}
		if original != d.readCancel() { t.Fatal("lost waiting reader") }
		time.Sleep(time.Second)
		synctest.Wait()
		state(t, original, false)
		d.SetReadDeadline(time.Now().Add(5 * time.Millisecond))
		time.Sleep(6 * time.Millisecond)
		synctest.Wait()
		state(t, original, true)
		state(t, d.writeCancel(), false)
		d.SetDeadline(time.Now().Add(time.Hour))
		r, w := d.readCancel(), d.writeCancel()
		if r == original { t.Fatal("expired channel was reused") }
		d.SetDeadline(time.Time{})
		time.Sleep(2*time.Hour)
		synctest.Wait()
		state(t, r, false)
		state(t, w, false)
		// Preserve the pinned behavior after a stopped timer and a zero deadline.
		d.SetDeadline(time.Now().Add(time.Second))
		if r == d.readCancel() || w == d.writeCancel() || first == d.readTimer {
			t.Fatal("reused a stopped timer after clearing")
		}
		d.SetWriteDeadline(time.Now().Add(-1))
		state(t, d.writeCancel(), true)
		state(t, d.readCancel(), false)
		d.SetWriteDeadline(time.Time{})
		state(t, d.writeCancel(), false)
		d.SetDeadline(time.Now())
		state(t, d.readCancel(), true)
		state(t, d.writeCancel(), true)
		d.SetDeadline(time.Time{})
		state(t, d.readCancel(), false)
		state(t, d.writeCancel(), false)
	})
}

func TestProofCallbackAlreadyRunning(t *testing.T) {
	var d deadlineTimer
	d.init()
	old := d.readCancelCh
	entered, release, done := make(chan struct{}), make(chan struct{}), make(chan struct{})
	d.readTimer = time.AfterFunc(0, func() {
		close(entered)
		<-release
		close(old)
		close(done)
	})
	<-entered
	prev := d.readTimer
	d.SetReadDeadline(time.Now().Add(time.Minute))
	close(release)
	<-done
	if prev == d.readTimer || d.readCancel() == old { t.Fatal("running callback reused") }
	state(t, old, true)
	state(t, d.readCancel(), false)
	d.SetDeadline(time.Time{})
}

func TestProofReplacedChannel(t *testing.T) {
	// Force the defensive arm: Stop succeeds but the channel is already closed.
	var d deadlineTimer
	d.init()
	d.SetWriteDeadline(time.Now().Add(time.Minute))
	a, c := d.writeTimer, d.writeCancelCh
	close(c)
	d.SetWriteDeadline(time.Now().Add(time.Minute))
	if a == d.writeTimer || c == d.writeCancel() { t.Fatal("callback targets retired channel") }
	state(t, d.writeCancel(), false)
	d.SetDeadline(time.Time{})
}

func TestProofContended(t *testing.T) {
	var d deadlineTimer
	d.init()
	var wg sync.WaitGroup
	for i:=0; i<8; i++ {
		wg.Add(1)
		go func(k int) {
			defer wg.Done()
			for j:=0; j<1500; j++ {
				at := time.Now().Add(time.Duration(j%3+1)*time.Microsecond)
				switch (j+k)%7 {
				case 0: d.SetReadDeadline(at)
				case 1: d.SetWriteDeadline(at)
				case 2: d.SetDeadline(time.Time{})
				case 3: d.SetReadDeadline(time.Now().Add(-time.Second))
				case 4: d.SetDeadline(at)
				case 5: d.SetDeadline(time.Now().Add(time.Hour))
				default:
					select {case <-d.readCancel(): case <-d.writeCancel(): default:}
					runtime.Gosched()
				}
			}
		}(i)
	}
	wg.Wait()
	d.SetDeadline(time.Now().Add(time.Hour))
	time.Sleep(2*time.Millisecond)
	state(t,d.readCancel(),false)
	state(t,d.writeCancel(),false)
	d.SetDeadline(time.Time{})
}

func TestProofQuiescence(t *testing.T) {
	// synctest fails on stranded goroutines. Let even the last expiry finish.
	synctest.Test(t,func(t *testing.T) {
		for i:=0;i<1000;i++ {
			var d deadlineTimer
			d.init()
			for j:=0;j<20;j++ { d.SetDeadline(time.Now().Add(time.Second)) }
			if i%2==0 { d.SetDeadline(time.Time{}) }
		}
		time.Sleep(2*time.Second)
		synctest.Wait()
	})
}
