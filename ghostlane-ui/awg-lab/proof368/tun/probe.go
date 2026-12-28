// SPDX-License-Identifier: Apache-2.0
// Diagnostic for the pinned sleep helper, independent of all proxy variants.
// No concurrent access. Expected true, 2 with an ordinary CAS.
package main

import (
    "fmt"
    "runtime"
    gsync "gvisor.dev/gvisor/pkg/sync"
)

func main() {
    var v uintptr = 1
    ok := gsync.RaceUncheckedAtomicCompareAndSwapUintptr(&v, 1, 2)
    fmt.Printf("%s CAS(1,1,2) success=%t value=%d\n",runtime.GOARCH,ok,v)
}
