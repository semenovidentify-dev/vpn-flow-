//go:build darwin && cgo

#import <Foundation/Foundation.h>
#import <Security/Security.h>
#include <string.h>

// The report only contains public signing metadata about this application.
// No Keychain operations, TCC database access or permission requests.
static NSString *HFHex(NSData *data) {
    if (![data isKindOfClass:NSData.class] || !data.length) return @"";
    NSMutableString *hex = [NSMutableString stringWithCapacity:data.length * 2];
    const unsigned char *p = data.bytes;
    for (NSUInteger i = 0; i < data.length; i++) [hex appendFormat:@"%02x", p[i]];
    return hex;
}
static NSDictionary *HFStaticSigningInfo(SecStaticCodeRef code) {
    if (!code) return @{};
    CFDictionaryRef raw = NULL;
    OSStatus status = SecCodeCopySigningInformation((SecCodeRef)code, kSecCSSigningInformation, &raw);
    NSMutableDictionary *result = [NSMutableDictionary dictionaryWithObject:@(status) forKey:@"info_status"];
    if (status == errSecSuccess && raw) {
        NSDictionary *info = (__bridge NSDictionary *)raw;
        NSString *identifier = info[(__bridge NSString *)kSecCodeInfoIdentifier];
        if ([identifier isKindOfClass:NSString.class]) result[@"identifier"] = identifier;
        result[@"cdhash"] = HFHex(info[(__bridge NSString *)kSecCodeInfoUnique]);
    }
    if (raw) CFRelease(raw);
    SecRequirementRef requirement = NULL;
    status = SecCodeCopyDesignatedRequirement(code, kSecCSDefaultFlags, &requirement);
    result[@"requirement_status"] = @(status);
    if (status == errSecSuccess && requirement) {
        CFStringRef text = NULL;
        status = SecRequirementCopyString(requirement, kSecCSDefaultFlags, &text);
        if (status == errSecSuccess && text) result[@"requirement"] = (__bridge NSString *)text;
        if (text) CFRelease(text);
    }
    if (requirement) CFRelease(requirement);
    return result;
}
char *homeflow_code_identity_json(void) {
    @autoreleasepool {
        NSMutableDictionary *report = [NSMutableDictionary dictionary];
        SecCodeRef self = NULL;
        SecStaticCodeRef selfStatic = NULL, disk = NULL;
        OSStatus status = SecCodeCopySelf(kSecCSDefaultFlags, &self);
        report[@"self_status"] = @(status);
        if (status == errSecSuccess && self) {
            report[@"dynamic_validity"] = @(SecCodeCheckValidity(self, kSecCSDefaultFlags, NULL));
            status = SecCodeCopyStaticCode(self, kSecCSDefaultFlags, &selfStatic);
            report[@"self_static_status"] = @(status);
            if (status == errSecSuccess && selfStatic) {
                report[@"self_static"] = HFStaticSigningInfo(selfStatic);
            }
        }
        NSURL *url = NSBundle.mainBundle.bundleURL;
        if (url) {
            status = SecStaticCodeCreateWithPath((__bridge CFURLRef)url, kSecCSDefaultFlags, &disk);
            report[@"disk_status"] = @(status);
            if (status == errSecSuccess && disk) {
                report[@"disk_validity"] = @(SecStaticCodeCheckValidity(disk, kSecCSDefaultFlags, NULL));
                report[@"disk"] = HFStaticSigningInfo(disk);
            }
        }
        NSString *a = report[@"self_static"][@"cdhash"];
        NSString *b = report[@"disk"][@"cdhash"];
        // In Objective-C a logical && expression has type int. Boxing it directly
        // creates a numeric NSNumber (0/1), not a JSON boolean. Emit the
        // actual CFBoolean-backed literals required by the readiness protocol.
        report[@"static_identity_matches_disk"] = (a.length > 0 && b.length > 0 && [a isEqualToString:b]) ? @YES : @NO;
        if (disk) CFRelease(disk);
        if (selfStatic) CFRelease(selfStatic);
        if (self) CFRelease(self);
        NSData *data = [NSJSONSerialization dataWithJSONObject:report options:0 error:NULL];
        if (!data) return NULL;
        NSString *json = [[[NSString alloc] initWithData:data encoding:NSUTF8StringEncoding] autorelease];
        return json ? strdup(json.UTF8String) : NULL;
    }
}
