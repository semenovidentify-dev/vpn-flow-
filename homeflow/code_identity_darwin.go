//go:build darwin && cgo

package main

/*
#cgo LDFLAGS: -framework Foundation -framework Security
#include <stdlib.h>
char *homeflow_code_identity_json(void);
*/
import "C"
import("encoding/json";"errors";"unsafe")

func nativeCodeIdentity()object{
 p:=C.homeflow_code_identity_json()
 if p==nil{return failure(errors.New("Security.framework не вернул отчёт"))}
 defer C.free(unsafe.Pointer(p))
 var report object
 if e:=json.Unmarshal([]byte(C.GoString(p)),&report);e!=nil{return failure(errors.New("Не удалось разобрать отчёт подписи"))}
 return ok(report)
}
