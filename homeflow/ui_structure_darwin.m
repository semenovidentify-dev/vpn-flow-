//go:build darwin && cgo

#import <AppKit/AppKit.h>
#import <ApplicationServices/ApplicationServices.h>
#include "ui_structure.h"
#include "ui_structure_readback.h"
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

// AX action names describe capabilities only, not permission to execute.
// Never publish arbitrary action names or retrieve editable field values.
static const CFStringRef HFUIActions[HF_UI_ACTION_COUNT] = {
    CFSTR("AXPress"), CFSTR("AXIncrement"), CFSTR("AXDecrement"),
    CFSTR("AXShowMenu"), CFSTR("AXConfirm"), CFSTR("AXCancel"), CFSTR("AXRaise")
};

static BOOL HFUIRoleToken(CFStringRef role, char out[HF_UI_ROLE_BYTES]) {
    if (!CFStringGetCString(role,out,HF_UI_ROLE_BYTES,kCFStringEncodingASCII)) return NO;
    size_t n=strlen(out);
    if(n<3||out[0]!='A'||out[1]!='X')return NO;
    for(size_t i=2;i<n;i++) {
        char c=out[i];
        if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')))return NO;
    }
    return YES;
}

// Soft traversal deadline reserves time for final focused-window validation.
static BOOL HFUITraversalStop(uintptr_t handle,double deadline,HFUIStructure *out) {
    if(HomeFlowWindowCancelled(handle)){if(out)out->partial=1;return YES;}
    if(NSProcessInfo.processInfo.systemUptime>=deadline){
        if(out){out->partial=1;out->budget_limited=1;}
        return YES;
    }
    return NO;
}

static void HFUIDiscoverActions(AXUIElementRef node, HFUINode *entry, uintptr_t handle) {
    if(HomeFlowWindowCancelled(handle))return;
    CFArrayRef names=NULL;
    AXError err=AXUIElementCopyActionNames(node,&names);
    if(err==kAXErrorSuccess && names && CFGetTypeID(names)==CFArrayGetTypeID() &&
       CFArrayGetCount(names)<=64) {
        BOOL valid=YES;
        for(CFIndex i=0;i<CFArrayGetCount(names);i++) {
            CFTypeRef action=CFArrayGetValueAtIndex(names,i);
            if(!action||CFGetTypeID(action)!=CFStringGetTypeID()){valid=NO;break;}
            for(unsigned bit=0;bit<HF_UI_ACTION_COUNT;bit++)
                if(CFEqual(action,HFUIActions[bit]))entry->actions|=(uint32_t)1<<bit;
        }
        if(valid)entry->actions_known=1;
        else entry->actions=0;
    }
    if(names)CFRelease(names);
}

// Read bounded labels only for explicitly supported non-editable controls.
// AXTitle is application-supplied data, never an instruction or authorization.
static BOOL HFUILabelRole(const char *role) {
    return strcmp(role,"AXButton")==0 || strcmp(role,"AXCheckBox")==0 ||
           strcmp(role,"AXRadioButton")==0 || strcmp(role,"AXMenuButton")==0 ||
           strcmp(role,"AXPopUpButton")==0 || strcmp(role,"AXMenuItem")==0 ||
           strcmp(role,"AXSlider")==0 || strcmp(role,"AXIncrementor")==0 || strcmp(role,"AXScrollBar")==0;
}

static void HFUIControlDetails(AXUIElementRef node,HFUINode *entry,uintptr_t handle,double deadline,HFUIStructure *out) {
    if(!entry->actions_known||!entry->actions||HFUITraversalStop(handle,deadline,out))return;
    CFTypeRef enabled=NULL;
    AXError err=AXUIElementCopyAttributeValue(node,kAXEnabledAttribute,&enabled);
    if(err==kAXErrorSuccess&&enabled==kCFBooleanFalse)entry->enabled=1;
    else if(err==kAXErrorSuccess&&enabled==kCFBooleanTrue)entry->enabled=2;
    if(enabled)CFRelease(enabled);
    if(!HFUILabelRole(entry->role)||HFUITraversalStop(handle,deadline,out))return;
    CFTypeRef title=NULL;
    err=AXUIElementCopyAttributeValue(node,kAXTitleAttribute,&title);
    if(err==kAXErrorSuccess&&title&&CFGetTypeID(title)==CFStringGetTypeID()) {
        CFIndex length=CFStringGetLength((CFStringRef)title);
        if(length>0&&length<=128) {
            // Embedded NULs must not turn a different label into a match.
            BOOL clean=YES;
            for(CFIndex i=0;i<length;i++)if(CFStringGetCharacterAtIndex((CFStringRef)title,i)==0){clean=NO;break;}
            if(clean&&!CFStringGetCString((CFStringRef)title,entry->label,HF_UI_LABEL_BYTES,kCFStringEncodingUTF8))
                entry->label[0]=0;
        }
    }
    if(title)CFRelease(title);
}

static void HFUIVisit(AXUIElementRef node,pid_t pid,int depth,int parent,uintptr_t handle,
                      CFMutableSetRef seen,HFUIStructure *out,HFUIRefs *refs,double deadline) {
    if (HFUITraversalStop(handle,deadline,out) || out->visited >= HF_UI_MAX_NODES || depth > 8) {out->partial=1;return;}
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
    int id=out->visited++;
    HFUINode *entry=&out->nodes[id];
    entry->parent=parent;
    if(valid)valid=HFUIRoleToken((CFStringRef)role,entry->role);
    if(valid)index=HFUIRoleIndex((CFStringRef)role);
    else strcpy(entry->role,"AXUnknown");
    entry->category=index;
    if(role)CFRelease(role);
    out->roles[index]++;
    if (!valid) {out->partial=1;return;}
    if(HFUITraversalStop(handle,deadline,out))return;
    HFUIDiscoverActions(node,entry,handle);
    HFUIControlDetails(node,entry,handle,deadline,out);
    if(refs&&entry->enabled==2&&entry->actions_known&&(entry->actions&7u)&&entry->label[0]&&
       HFUILabelRole(entry->role)&&!HomeFlowWindowCancelled(handle)) {
        refs->items[id]=(uintptr_t)CFRetain(node);
    }
    // Do not descend into editable controls. Never read AXValue, selected
    // text, description, URLs, or document content.
    if (index==1) {out->partial=1;return;}
    if (HFUITraversalStop(handle,deadline,out)) return;
    CFIndex count=0;
    err=AXUIElementGetAttributeValueCount(node,kAXChildrenAttribute,&count);
    if (err==kAXErrorNoValue || err==kAXErrorAttributeUnsupported) return;
    if (err!=kAXErrorSuccess || count<0) {out->partial=1;return;}
    if (!count) return;
    if (depth>=8 || out->visited>=HF_UI_MAX_NODES) {out->partial=1;return;}
    CFIndex limit=count>24?24:count;
    if (limit<count) out->partial=1;
    CFArrayRef children=NULL;
    if (HFUITraversalStop(handle,deadline,out)) return;
    err=AXUIElementCopyAttributeValues(node,kAXChildrenAttribute,0,limit,&children);
    if (err!=kAXErrorSuccess || !children || CFGetTypeID(children)!=CFArrayGetTypeID()) {
        if(children)CFRelease(children);
        out->partial=1;return;
    }
    CFIndex got=CFArrayGetCount(children);
    if(got!=limit)out->partial=1;
    if(got>limit)got=limit;
    for(CFIndex i=0;i<got;i++) {
        if(HFUITraversalStop(handle,deadline,out)||out->visited>=HF_UI_MAX_NODES){out->partial=1;break;}
        HFUIVisit((AXUIElementRef)CFArrayGetValueAtIndex(children,i),pid,depth+1,id,handle,seen,out,refs,deadline);
    }
    CFRelease(children);
}

void homeflow_ui_refs_release(HFUIRefs *refs) {
    if(!refs)return;
    for(int i=0;i<HF_UI_MAX_NODES;i++){
        if(refs->items[i])CFRelease((CFTypeRef)refs->items[i]);
        refs->items[i]=0;
    }
}

int homeflow_ui_refs_same(const HFUIRefs *a,const HFUIRefs *b,int index) {
    if(!a||!b||index<0||index>=HF_UI_MAX_NODES||!a->items[index]||!b->items[index])return 0;
    return CFEqual((CFTypeRef)a->items[index],(CFTypeRef)b->items[index])?1:0;
}

int homeflow_ui_structure_bound(int pid,uintptr_t handle,uintptr_t expected,HFUIStructure *out,HFUIRefs *refs) {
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
        // Reject A -> B -> A races at the exact point where the root is selected.
        if(expected&&!CFEqual((CFTypeRef)expected,window)) {result=3;goto done;}
        seen=CFSetCreateMutable(kCFAllocatorDefault,0,&kCFTypeSetCallBacks);
        if(!seen)goto done;
        double deadline=NSProcessInfo.processInfo.systemUptime+2.4;
        HFUIVisit((AXUIElementRef)window,pid,0,-1,handle,seen,out,refs,deadline);
        if(HomeFlowWindowCancelled(handle)){result=8;goto done;}
        if(out->visited<1||strcmp(out->nodes[0].role,"AXWindow")!=0||app.terminated||app.hidden||!AXIsProcessTrusted()||
           ![app isEqual:[NSRunningApplication runningApplicationWithProcessIdentifier:pid]])goto done;
        err=AXUIElementCopyAttributeValue(ax,kAXFocusedWindowAttribute,&current);
        if(err==kAXErrorSuccess&&current&&CFGetTypeID(current)==AXUIElementGetTypeID()&&CFEqual(current,window))
            result=HomeFlowWindowCancelled(handle)?8:0;
    done:
        if(result!=0)homeflow_ui_refs_release(refs);
        if(seen)CFRelease(seen);
        if(current)CFRelease(current);
        if(window)CFRelease(window);
        CFRelease(ax);
        return result;
    }
}

static AXUIElementRef HFUIFocusedWindow(int pid) {
    if(pid<=0||!AXIsProcessTrusted()||pid==NSRunningApplication.currentApplication.processIdentifier)return NULL;
    NSRunningApplication *app=[NSRunningApplication runningApplicationWithProcessIdentifier:pid];
    if(!app||app.terminated||app.hidden||!app.finishedLaunching)return NULL;
    AXUIElementRef ax=AXUIElementCreateApplication(pid);
    if(!ax)return NULL;
    AXUIElementSetMessagingTimeout(ax,0.25f);
    CFTypeRef value=NULL;
    AXError err=AXUIElementCopyAttributeValue(ax,kAXFocusedWindowAttribute,&value);
    CFRelease(ax);
    pid_t actual=0;
    if(err!=kAXErrorSuccess||!value||CFGetTypeID(value)!=AXUIElementGetTypeID()||
       AXUIElementGetPid((AXUIElementRef)value,&actual)!=kAXErrorSuccess||actual!=pid||
       app.terminated||app.hidden||
       ![app isEqual:[NSRunningApplication runningApplicationWithProcessIdentifier:pid]]) {
        if(value)CFRelease(value);
        return NULL;
    }
    return (AXUIElementRef)value;
}

uintptr_t homeflow_ui_window_hold(int pid) {
    @autoreleasepool {return (uintptr_t)HFUIFocusedWindow(pid);}
}

int homeflow_ui_window_matches(int pid,uintptr_t held) {
    @autoreleasepool {
        if(!held)return 0;
        AXUIElementRef current=HFUIFocusedWindow(pid);
        if(!current)return 0;
        BOOL same=CFEqual((CFTypeRef)held,current);
        CFRelease(current);
        return same?1:0;
    }
}

void homeflow_ui_window_release(uintptr_t held) {
    if(held)CFRelease((CFTypeRef)held);
}

int homeflow_ui_window_title(int pid,uintptr_t held,char *out,int capacity) {
    @autoreleasepool {
        if(!out||capacity<2||!held||!homeflow_ui_window_matches(pid,held))return 0;
        out[0]=0;
        CFTypeRef title=NULL;
        AXError err=AXUIElementCopyAttributeValue((AXUIElementRef)held,kAXTitleAttribute,&title);
        BOOL valid=NO;
        if(err==kAXErrorSuccess&&title&&CFGetTypeID(title)==CFStringGetTypeID()){
            CFIndex count=CFStringGetLength((CFStringRef)title);
            if(count>0&&count<=128){
                valid=YES;
                for(CFIndex i=0;i<count;i++)if(CFStringGetCharacterAtIndex((CFStringRef)title,i)==0){valid=NO;break;}
                if(valid)valid=CFStringGetCString((CFStringRef)title,out,capacity,kCFStringEncodingUTF8);
            }
        }
        if(title)CFRelease(title);
        if(!valid)out[0]=0;
        return valid?1:0;
    }
}

// An inactive window can still receive AXPress. Never act on a minimized
// window or on a non-window root, including unknown attribute states.
static BOOL HFUIWritableWindow(AXUIElementRef window) {
    if(!window)return NO;
    AXUIElementSetMessagingTimeout(window,0.25f);
    CFTypeRef role=NULL,minimized=NULL;
    AXError err=AXUIElementCopyAttributeValue(window,kAXRoleAttribute,&role);
    BOOL valid=err==kAXErrorSuccess&&role&&CFGetTypeID(role)==CFStringGetTypeID()&&CFEqual(role,kAXWindowRole);
    if(role)CFRelease(role);
    if(!valid)return NO;
    err=AXUIElementCopyAttributeValue(window,kAXMinimizedAttribute,&minimized);
    valid=err==kAXErrorSuccess&&minimized==kCFBooleanFalse;
    if(minimized)CFRelease(minimized);
    return valid;
}

// Strictly numeric values of adjustment controls only, never text or
// document fields. Raw numbers remain in this stack frame.
static BOOL HFUIReadAdjustment(AXUIElementRef target,double *out) {
    CFTypeRef value=NULL;
    AXError err=AXUIElementCopyAttributeValue(target,kAXValueAttribute,&value);
    BOOL valid=err==kAXErrorSuccess&&value&&CFGetTypeID(value)==CFNumberGetTypeID()&&
        CFNumberGetValue((CFNumberRef)value,kCFNumberDoubleType,out)&&isfinite(*out);
    if(value)CFRelease(value);
    return valid;
}

static BOOL HFUITargetWindow(AXUIElementRef target,uintptr_t held) {
    CFTypeRef owner=NULL;
    AXError err=AXUIElementCopyAttributeValue(target,kAXWindowAttribute,&owner);
    BOOL same=err==kAXErrorSuccess&&owner&&CFGetTypeID(owner)==AXUIElementGetTypeID()&&CFEqual(owner,(CFTypeRef)held);
    if(owner)CFRelease(owner);
    return same;
}

int homeflow_ui_refs_action(int pid,uintptr_t handle,uintptr_t held,
    const HFUIRefs *original,const HFUIRefs *latest,int index,
    const char *role,const char *label,const char *window_title,int action) {
    @autoreleasepool {
        if(HomeFlowWindowCancelled(handle))return 8;
        if(!held||!role||!label||!window_title||!AXIsProcessTrusted()||
           !homeflow_ui_refs_same(original,latest,index)||!HFUIWritableWindow((AXUIElementRef)held))return 6;
        // Explicit action/role combinations only. Never accept arbitrary AX action names.
        BOOL allowed=NO;
        if(action==0)allowed=strcmp(role,"AXButton")==0||strcmp(role,"AXCheckBox")==0||
            strcmp(role,"AXRadioButton")==0||strcmp(role,"AXMenuButton")==0||strcmp(role,"AXPopUpButton")==0;
        else if(action==1||action==2)allowed=strcmp(role,"AXSlider")==0||
            strcmp(role,"AXIncrementor")==0||strcmp(role,"AXScrollBar")==0;
        if(!allowed)return 6;
        uint32_t mask=(uint32_t)1<<action;
        AXUIElementRef target=(AXUIElementRef)latest->items[index];
        pid_t actual=0;
        if(AXUIElementGetPid(target,&actual)!=kAXErrorSuccess||actual!=pid)return 6;
        NSRunningApplication *app=[NSRunningApplication runningApplicationWithProcessIdentifier:pid];
        if(!app||app.terminated||app.hidden||pid==NSRunningApplication.currentApplication.processIdentifier)return 6;
        char title[HF_UI_LABEL_BYTES]={0};
        if(!homeflow_ui_window_title(pid,held,title,sizeof(title))||strcmp(title,window_title)!=0)return 6;
        if(HomeFlowWindowCancelled(handle))return 8;
        // The target must still belong to the exact original window.
        if(!HFUITargetWindow(target,held)||HomeFlowWindowCancelled(handle))return 6;
        AXError err;
        HFUINode details={0};
        CFTypeRef actualRole=NULL;
        err=AXUIElementCopyAttributeValue(target,kAXRoleAttribute,&actualRole);
        BOOL roleOK=err==kAXErrorSuccess&&actualRole&&CFGetTypeID(actualRole)==CFStringGetTypeID()&&
            HFUIRoleToken((CFStringRef)actualRole,details.role)&&strcmp(details.role,role)==0;
        if(actualRole)CFRelease(actualRole);
        if(!roleOK)return 6;
        HFUIDiscoverActions(target,&details,handle);
        HFUIControlDetails(target,&details,handle,INFINITY,NULL);
        if(!details.actions_known||!(details.actions&mask)||details.enabled!=2||strcmp(details.label,label)!=0)return 6;
        if(!AXIsProcessTrusted()||app.terminated||app.hidden||
           ![app isEqual:[NSRunningApplication runningApplicationWithProcessIdentifier:pid]]||
           !HFUIWritableWindow((AXUIElementRef)held)||!homeflow_ui_window_matches(pid,held)||HomeFlowWindowCancelled(handle))return 6;
        double before=0;
        BOOL readable=action!=0&&HFUIReadAdjustment(target,&before);
        // Reading the initial value is another IPC boundary.
        if(HomeFlowWindowCancelled(handle)||!AXIsProcessTrusted()||
           !HFUITargetWindow(target,held)||!homeflow_ui_window_matches(pid,held)||
           HomeFlowWindowCancelled(handle))return 6;
        // Exactly one native action. An AX error may still mean it was applied.
        err=AXUIElementPerformAction(target,HFUIActions[action]);
        if(err!=kAXErrorSuccess)return 9;
        if(!readable)return 0;
        for(int attempt=0;attempt<3;attempt++){
            if(HomeFlowWindowCancelled(handle))break;
            if(attempt)[NSThread sleepForTimeInterval:0.08];
            double after=0;
            if(HomeFlowWindowCancelled(handle)||!AXIsProcessTrusted()||
               !HFUITargetWindow(target,held)||!homeflow_ui_window_matches(pid,held)||
               !HFUIReadAdjustment(target,&after)||HomeFlowWindowCancelled(handle))break;
            int direction=HFUIAdjustmentDirection(action,before,after);
            if(direction==1&&HFUITargetWindow(target,held)&&
               homeflow_ui_window_matches(pid,held)&&!HomeFlowWindowCancelled(handle))return 10;
            // Do not retry the action, even if a read reports no change.
        }
        return 0;
    }
}
