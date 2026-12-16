//go:build !darwin

package main
import("context";"errors")
func nativeAXInspect(context.Context)(string,string,string,[]screenControl,error){return "","","",nil,errors.New("Требуется macOS")}
func nativeAXPress(context.Context,string,string,string,string,string)(string,error){return "",errors.New("Требуется macOS")}

func nativeReadResponse(context.Context,int32)object{return failure(errors.New("Требуется macOS"))}
func nativeWindowText(context.Context)object{return failure(errors.New("Требуется macOS"))}
func nativeAXInspectFiltered(context.Context,string)(string,string,string,[]screenControl,error){return "","","",nil,errors.New("Требуется macOS")}
func nativeAXLabPress(context.Context,string,string,string)(string,error){return "",errors.New("Требуется macOS")}

func nativeAXLabFind(context.Context,string)(string,string,string,int,error){return "","","",0,errors.New("Требуется macOS")}
