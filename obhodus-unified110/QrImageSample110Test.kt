package org.olcbox.app.ui.activities

fun main(){
    var count=0
    for(w in 1..16000){
        for(h in intArrayOf(1,1800,1801,16000)){
            val n=qrImageSample110(w,h)
            check(n in 1..16 && (n and (n-1))==0)
            val longest=maxOf(w,h)
            check((longest+n-1)/n<=1800)
            if(n>1)check((longest+n/2-1)/(n/2)>1800)
            check(n==qrImageSample110(h,w))
            count++
        }
    }
    for((w,h) in listOf(0 to 1,1 to 0,-1 to 2,16001 to 1,1 to 16001,Int.MAX_VALUE to 1)){
        check(runCatching{qrImageSample110(w,h)}.isFailure)
        count++
    }
    check(count==64006)
    println("OBHODUS110_QR_IMAGE_SAMPLE_ZERO_SAFE_BOUNDED_64006_PASS")
}
