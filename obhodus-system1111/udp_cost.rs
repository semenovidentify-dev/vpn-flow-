// Standalone host-only model of the two host-buffer ownership paths.
// Counts allocator calls on a warm flow. No tunnel, cryptography, or server here.
use std::alloc::{GlobalAlloc, Layout, System};
use std::hint::black_box;
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};
use std::net::Ipv4Addr;
static ALLOC: AtomicUsize = AtomicUsize::new(0);
static REALLOC: AtomicUsize = AtomicUsize::new(0);
struct Count;
#[global_allocator]
static HEAP: Count = Count;
// Forward the identical pointer/layout to System without reentering the allocator.
unsafe impl GlobalAlloc for Count {
    unsafe fn alloc(&self,l: Layout) -> *mut u8 { ALLOC.fetch_add(1,Relaxed); unsafe {System.alloc(l)} }
    unsafe fn dealloc(&self,p:*mut u8,l:Layout) { unsafe {System.dealloc(p,l)} }
    unsafe fn realloc(&self,p:*mut u8,l:Layout,n:usize) -> *mut u8 {
        REALLOC.fetch_add(1,Relaxed); unsafe {System.realloc(p,l,n)}
    }
}
fn main() {
    for label in ["domain","ipv4_short","ipv4_long"] {
        for after in [false,true] {
            ALLOC.store(0,Relaxed);
            REALLOC.store(0,Relaxed);
            for _ in 0..100_000 {
                let v = black_box(match label {
                    "domain" => black_box(b"media.example.test").to_vec(),
                    "ipv4_short" => black_box(Ipv4Addr::new(10,0,0,1)).to_string().into_bytes(),
                    _ => black_box(Ipv4Addr::new(198,151,100,201)).to_string().into_bytes(),
                });
                if after {
                    let key=black_box(v.into_boxed_slice());
                    black_box(key.as_ref());
                } else {
                    let key: Box<[u8]>=black_box(v.as_slice().into());
                    black_box(key.as_ref());
                    black_box(v.as_slice());
                }
            }
            let a=ALLOC.load(Relaxed);
            let r=REALLOC.load(Relaxed);
            println!("HOST_KEY_MODEL class={label} candidate={after} n=100000 alloc={a} realloc={r}");
        }
    }
}