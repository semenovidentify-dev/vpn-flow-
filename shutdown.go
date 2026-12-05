package main

import (
 "context"
 "time"
)

// Stop accepting new connections, but finish in-flight API operations before
// releasing the data-directory lock or exiting the process.
func (a *App) stopServer() {
 if a.server == nil || a.stopDone == nil { return }
 a.stopOnce.Do(func() {
  go func() {
   defer close(a.stopDone)
   ctx, cancel := context.WithTimeout(context.Background(), 135*time.Second)
   defer cancel()
   if err := a.server.Shutdown(ctx); err != nil { _ = a.server.Close() }
  }()
 })
}
