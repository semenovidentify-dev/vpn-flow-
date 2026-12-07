//go:build (darwin || linux) && cgo

package main

/*
#define _GNU_SOURCE
#include <sys/types.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <errno.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#ifdef __linux__
#include <sys/syscall.h>
#endif

// All child paths are single validated names. Do not follow symlinks,
// copy across volumes, or replace a destination. Keep directory descriptors
// open through the operation. A concurrently modified source may still
// make the result uncertain; the caller must never retry blindly.
static int hf_move_exclusive(const char *root,const char *src,const char *parent,const char *folder,unsigned long long dev,unsigned long long ino,long long size,int *didMove) {
 int r=-1,p=-1,d=-1,rc=0;
 struct stat st,after;
 *didMove=0;
 r=open(root,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
 if(r<0) return errno;
 p=r;
 if(parent[0]) {
  if(mkdirat(r,parent,0755)!=0 && errno!=EEXIST){rc=errno;goto done;}
  p=openat(r,parent,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
  if(p<0){rc=errno;goto done;}
 }
 if(mkdirat(p,folder,0755)!=0 && errno!=EEXIST){rc=errno;goto done;}
 d=openat(p,folder,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
 if(d<0){rc=errno;goto done;}
 if(fstatat(r,src,&st,AT_SYMLINK_NOFOLLOW)!=0){rc=errno;goto done;}
 if((unsigned long long)st.st_dev!=dev || (unsigned long long)st.st_ino!=ino || (long long)st.st_size!=size || (!S_ISREG(st.st_mode)&&!S_ISDIR(st.st_mode))){rc=ESTALE;goto done;}
#ifdef __APPLE__
 if(renameatx_np(r,src,d,src,RENAME_EXCL)!=0){rc=errno;goto done;}
#elif defined(SYS_renameat2)
 if(syscall(SYS_renameat2,r,src,d,src,1)!=0){rc=errno;goto done;}
#else
 rc=ENOSYS;goto done;
#endif
 *didMove=1;
 if(fstatat(d,src,&after,AT_SYMLINK_NOFOLLOW)!=0 || after.st_dev!=st.st_dev || after.st_ino!=st.st_ino){rc=EAGAIN;goto done;}
 if(fstatat(r,src,&after,AT_SYMLINK_NOFOLLOW)==0 || errno!=ENOENT){rc=EAGAIN;goto done;}
 done:
 if(d>=0)close(d);
 if(p>=0 && p!=r)close(p);
 if(r>=0)close(r);
 return rc;
}
*/
import "C"

import (
 "errors"
 "os"
 "syscall"
 "unsafe"
)

func nativeDownloadMove(root,src,parent,folder string,info os.FileInfo)(bool,error){
 if !downloadSafeComponent(src)||!downloadSafeComponent(folder)||(parent!=""&&!downloadSafeComponent(parent))||info==nil{return false,errors.New("invalid move plan")}
 st,ok:=info.Sys().(*syscall.Stat_t);if !ok{return false,errors.New("source identity unavailable")}
 a,b,c,d:=C.CString(root),C.CString(src),C.CString(parent),C.CString(folder)
 defer C.free(unsafe.Pointer(a));defer C.free(unsafe.Pointer(b));defer C.free(unsafe.Pointer(c));defer C.free(unsafe.Pointer(d))
 var moved C.int
 rc:=C.hf_move_exclusive(a,b,c,d,C.ulonglong(st.Dev),C.ulonglong(st.Ino),C.longlong(info.Size()),&moved)
 if rc!=0{return moved!=0,syscall.Errno(rc)}
 return moved!=0,nil
}
