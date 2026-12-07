// Host-only allocation measurement. Never included in the Android library.
use olc_vp8channel::vp9::Payloader;
use std::alloc::{GlobalAlloc, Layout, System};
use std::cell::Cell;
use std::hint::black_box;

#[derive(Clone, Copy, Default, Debug)]
struct Counts { alloc: u64, realloc: u64, requested: u64 }
thread_local! {
    static COUNT: Cell<Option<Counts>> = const { Cell::new(None) };
}
fn record(realloc: bool, size: usize) {
    let _ = COUNT.try_with(|cell| {
        if let Some(mut c) = cell.get() {
            if realloc { c.realloc += 1; } else { c.alloc += 1; }
            c.requested += size as u64;
            cell.set(Some(c));
        }
    });
}
struct MeasuredAllocator;
// Delegate unchanged to the system allocator; only count the current test thread.
unsafe impl GlobalAlloc for MeasuredAllocator {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let p = unsafe { System.alloc(layout) };
        if !p.is_null() { record(false, layout.size()); }
        p
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        let p = unsafe { System.alloc_zeroed(layout) };
        if !p.is_null() { record(false, layout.size()); }
        p
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let p = unsafe { System.realloc(ptr, layout, size) };
        if !p.is_null() { record(true, size); }
        p
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        unsafe { System.dealloc(ptr, layout) }
    }
}
#[global_allocator]
static ALLOC: MeasuredAllocator = MeasuredAllocator;
#[test]
fn report_payload_allocation_counts() {
    const ITER: u64 = 512;
    let mtu = 1188usize;
    for size in [80usize, 1400, 4096, 16384, 61440] {
        let data = vec![0xa5; size];
        let mut p = Payloader::with_picture_id(0);
        // Warm the same code path and initialize TLS outside the measured region.
        black_box(p.payload(mtu, &data));
        COUNT.with(|c| c.set(Some(Counts::default())));
        let mut fragments = 0usize;
        for _ in 0..ITER {
            let packets = black_box(p.payload(black_box(mtu), black_box(&data)));
            fragments += packets.len();
            black_box(&packets);
        }
        let counts = COUNT.with(|c| c.replace(None).unwrap());
        assert_eq!(fragments as u64 % ITER, 0);
        assert!(counts.alloc > 0);
        println!("ALLOC size={size} iterations={ITER} fragments={fragments} alloc={} realloc={} requested={}", counts.alloc, counts.realloc, counts.requested);
    }
}
