//go:build darwin && cgo

package main

/*
#cgo LDFLAGS: -framework CoreAudio -framework CoreFoundation
#include <CoreAudio/CoreAudio.h>
#include <CoreFoundation/CoreFoundation.h>
#include <stdlib.h>

// Observe the rate that Core Audio currently reports. Never write a device format.
typedef struct {
    char name[512];
    Float64 rate;
} HFOutput;

static int hfOutputList(HFOutput *rows, int capacity) {
    AudioObjectPropertyAddress prop = {
        kAudioHardwarePropertyDevices, kAudioObjectPropertyScopeGlobal, kAudioObjectPropertyElementMain
    };
    AudioDeviceID ids[256];
    UInt32 bytes = sizeof(ids);
    if (AudioObjectGetPropertyData(kAudioObjectSystemObject, &prop, 0, NULL, &bytes, ids)) return -1;
    int count = 0;
    for (UInt32 i = 0; i < bytes / sizeof(AudioDeviceID) && count < capacity; i++) {
        AudioDeviceID device = ids[i];
        AudioObjectPropertyAddress a = {
            kAudioDevicePropertyStreams, kAudioDevicePropertyScopeOutput, kAudioObjectPropertyElementMain
        };
        UInt32 size = 0;
        if (AudioObjectGetPropertyDataSize(device, &a, 0, NULL, &size) || !size) continue;
        a.mScope = kAudioObjectPropertyScopeGlobal;
        a.mSelector = kAudioDevicePropertyNominalSampleRate;
        size = sizeof(Float64);
        if (AudioObjectGetPropertyData(device, &a, 0, NULL, &size, &rows[count].rate)) continue;
        a.mSelector = kAudioObjectPropertyName;
        CFStringRef label = NULL;
        size = sizeof(label);
        if (AudioObjectGetPropertyData(device, &a, 0, NULL, &size, &label) || !label) continue;
        Boolean ok = CFStringGetCString(label, rows[count].name, sizeof(rows[count].name), kCFStringEncodingUTF8);
        CFRelease(label);
        if (ok) count++;
    }
    return count;
}
*/
import "C"

import (
    "errors"
    "math"
)

func nativeAudioOutputs() object {
    var rows [64]C.HFOutput
    count := int(C.hfOutputList(&rows[0], C.int(len(rows))))
    if count < 0 { return failure(errors.New("Core Audio не предоставил список выходов")) }
    devices := []object{}
    for i := 0; i < count; i++ {
        hz := float64(rows[i].rate)
        if hz > 0 && !math.IsInf(hz,0) {
            devices = append(devices, object{"name": C.GoString(&rows[i].name[0]), "hz": hz})
        }
    }
    return ok(object{"devices": devices})
}
