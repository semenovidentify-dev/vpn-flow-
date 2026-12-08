//go:build darwin && cgo

#import <AppKit/AppKit.h>
#import <ApplicationServices/ApplicationServices.h>
#include "ui_structure.h"
#include <string.h>

extern int HomeFlowWindowCancelled(uintptr_t handle);

static int HFUIRoleIndex(CFStringRef role) {
    if (CFEqual(role,CFSTR("AXButton")) || CFEqual(role,CFSTR("AXRadioButton"))) return 0;
    if (CFEqual(role,CFSTR("AXTextField")) || CFEqual(role,CFSTR("AXTextArea")) || CFEqual(role,CFSTR("AXComboBox"))) return 1;
    if (CFEqual(role,CFSTR("AXCheckBox"))) return 2;
    if (CFEqual(role,CFSTR("AXMenu")) || CFEqual(role,CFSTR("AXMenuItem")) || CFEqual(role,CFSTR("AXMenuButton")) || CFEqual(role,CFSTR("AXPopUpButton"))) return 3;
    if (CFEqual(role,CFSTR("AXTabGroup"))) return 4;
    if (CFEqual(role,CFSTR("AXList")) || CFEqual(role,CFSTR("AXOutline"))) return 5;
    if (CFEqual(role,CFSTR("AXTable"))) return 6;
    if (CFEqual(role,CFSTR("AXGroup")) || CFEqual(role,CFSTR("AXWindow")) || CFEqual(role,CFSTR("AXScrollArea")) || CFEqual(role,CFSTR("AXWebArea")) || CFEqual(role,CFSTR("AXSplitGroup"))) return 7;
    return 8;
}

static void HFUIVisit(AXUIElementRef node,pid_t pid,int depth,uintptr_t handle,
                      CFMutableSetRef seen,HFUIStructure *out) {
    if (HomeFlowWindowCancelled(handle) || out->visited >= HF_UI_MAX_NODES || depth > 8) {out->partial=1;return;}
    if (!node || CFGetTypeID(node)!=AXUIElementGetTypeID()) {out->partial=1;return;}
    if (CFSetContainsValue(seen,node)) return;
    pid_t actual=0;
    if (AXUIElementGetPid(node,&actual)!=kAXErrorSuccess || actual!=pid) {out->partial=1;return;}
    CFSetAddValue(seen,node);
    AXUIElementSetMessagingTimeout(node,0.25f);
    CFTypeRef role=NULL;
    AXError err=AXUIElementCopyAttributeValue(node,kAXRoleAttribute,&role);
    int index=8;
    BOOL valid=err==kAXErrorSuccess && role && CFGetTypeID(role)==CFStringGetTypeID();
    if (valid) index=HFUIRoleIndex((CFStringRef)role);
    if (role) CFRelease(role);
    out->visited++;
    out->roles[index]++;
    if (!valid) {out->partial=1;return;}
    // Do not descend into editable controls. Never read AXValue, AXTitle,
    // selected text, description, URLs, or any other user content.
    if (index==1) return;
    if (HomeFlowWindowCancelled(handle)) {out->partial=1;return;}
    CFIndex count=0;
    err=AXUIElementGetAttributeValueCount(node,kAXChildrenAttribute,&count);
    if (err==kAXErrorNoValue || err==kAXErrorAttributeUnsupported) return;
    if (err!=kAXErrorSuccess || count<0) {out->partial=1;return;}
    if (!count) return;
    if (depth>=8 || out->visited>=HF_UI_MAX_NODES) {out->partial=1;return;}
    CFIndex limit=count>24?24:count;
    if (limit<count) out->partial=1;
    CFArrayRef children=NULL;
    if (HomeFlowWindowCancelled(handle)) {out->partial=1;return;}
    err=AXUIElementCopyAttributeValues(node,kAXChildrenAttribute,0,limit,&children);
    if (err!=kAXErrorSuccess || !children || CFGetTypeID(children)!=CFArrayGetTypeID()) {
        if(children)CFRelease(children);
        out->partial=1;return;
    }
    CFIndex got=CFArrayGetCount(children);
    if(got!=limit)out->partial=1;
    if(got>limit)got=limit;
    for(CFIndex i=0;i<got;i++) {
        if(HomeFlowWindowCancelled(handle)||out->visited>=HF_UI_MAX_NODES){out->partial=1;break;}
        HFUIVisit((AXUIElementRef)CFArrayGetValueAtIndex(children,i),pid,depth+1,handle,seen,out);
    }
    CFRelease(children);
}

int homeflow_ui_structure(int pid,uintptr_t handle,HFUIStructure *out) {
    @autoreleasepool {
        if(!out)return 6;
        memset(out,0,sizeof(*out));
        if(HomeFlowWindowCancelled(handle))return 8;
        if(!AXIsProcessTrusted())return 1;
        if(pid<=0||pid==NSRunningApplication.currentApplication.processIdentifier)return 2;
        NSRunningApplication *app=[NSRunningApplication runningApplicationWithProcessIdentifier:pid];
        if(!app||app.terminated||app.hidden||!app.finishedLaunching)return 2;
        AXUIElementRef ax=AXUIElementCreateApplication(pid);
        if(!ax)return 2;
        AXUIElementSetMessagingTimeout(ax,0.25f);
        CFTypeRef window=NULL,current=NULL;
        CFMutableSetRef seen=NULL;
        int result=6;
        pid_t actual=0;
        AXError err=AXUIElementCopyAttributeValue(ax,kAXFocusedWindowAttribute,&window);
        if(err==kAXErrorAPIDisabled){result=1;goto done;}
        if(err!=kAXErrorSuccess||!window||CFGetTypeID(window)!=AXUIElementGetTypeID()||
           AXUIElementGetPid((AXUIElementRef)window,&actual)!=kAXErrorSuccess||actual!=pid){result=2;goto done;}
        seen=CFSetCreateMutable(kCFAllocatorDefault,0,&kCFTypeSetCallBacks);
        if(!seen)goto done;
        HFUIVisit((AXUIElementRef)window,pid,0,handle,seen,out);
        if(HomeFlowWindowCancelled(handle)){result=8;goto done;}
        if(out->visited<1||app.terminated||app.hidden||!AXIsProcessTrusted()||
           ![app isEqual:[NSRunningApplication runningApplicationWithProcessIdentifier:pid]])goto done;
        err=AXUIElementCopyAttributeValue(ax,kAXFocusedWindowAttribute,&current);
        if(err==kAXErrorSuccess&&current&&CFGetTypeID(current)==AXUIElementGetTypeID()&&CFEqual(current,window))
            result=HomeFlowWindowCancelled(handle)?8:0;
    done:
        if(seen)CFRelease(seen);
        if(current)CFRelease(current);
        if(window)CFRelease(window);
        CFRelease(ax);
        return result;
    }
}
