//go:build (!darwin && !linux) || !cgo

package main

import ("errors";"os")

func nativeDownloadMove(root,src,parent,folder string,info os.FileInfo)(bool,error){
 return false,errors.New("exclusive rename unavailable; nothing moved")
}
