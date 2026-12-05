//go:build darwin && cgo

package main

/*
#cgo LDFLAGS: -framework Security -framework CoreFoundation
#include <Security/Security.h>
#include <stdlib.h>
#include <string.h>
static const char *flowService = "media.semenov.salesflow.telegram";
static OSStatus flowFind(const char *account, UInt32 *len, void **data, SecKeychainItemRef *item) {
 return SecKeychainFindGenericPassword(NULL, (UInt32)strlen(flowService), flowService, (UInt32)strlen(account), account, len, data, item);
}
static OSStatus flowSave(const char *account, UInt32 len, const void *data) {
 SecKeychainItemRef item = NULL;
 OSStatus status = flowFind(account, NULL, NULL, &item);
 if (status == errSecItemNotFound) return SecKeychainAddGenericPassword(NULL, (UInt32)strlen(flowService), flowService, (UInt32)strlen(account), account, len, data, NULL);
 if (status != errSecSuccess) return status;
 status = SecKeychainItemModifyAttributesAndData(item, NULL, len, data);
 CFRelease(item);
 return status;
}
static OSStatus flowDelete(const char *account) {
 SecKeychainItemRef item = NULL;
 OSStatus status = flowFind(account, NULL, NULL, &item);
 if (status == errSecItemNotFound) return errSecSuccess;
 if (status != errSecSuccess) return status;
 status = SecKeychainItemDelete(item);
 CFRelease(item);
 return status;
}
*/
import "C"
import ("fmt";"unsafe")
type systemVault struct{}
func(systemVault) Load(account string)([]byte,error){
 a:=C.CString(account);defer C.free(unsafe.Pointer(a))
 var n C.UInt32;var p unsafe.Pointer
 status:=C.flowFind(a,&n,&p,nil)
 if status==C.errSecItemNotFound{return nil,errNoConnection}
 if status!=C.errSecSuccess{return nil,fmt.Errorf("Keychain status %d",int(status))}
 defer C.SecKeychainItemFreeContent(nil,p)
 if n==0||n>256<<10{return nil,fmt.Errorf("Keychain invalid data size")}
 return C.GoBytes(p,C.int(n)),nil
}
func(systemVault) Save(account string,b []byte)error{
 if len(b)==0||len(b)>256<<10{return fmt.Errorf("Keychain invalid data size")}
 a:=C.CString(account);defer C.free(unsafe.Pointer(a))
 p:=C.CBytes(b);defer C.free(p)
 if s:=C.flowSave(a,C.UInt32(len(b)),p);s!=C.errSecSuccess{return fmt.Errorf("Keychain status %d",int(s))};return nil
}
func(systemVault) Delete(account string)error{
 a:=C.CString(account);defer C.free(unsafe.Pointer(a))
 if s:=C.flowDelete(a);s!=C.errSecSuccess{return fmt.Errorf("Keychain status %d",int(s))};return nil
}
