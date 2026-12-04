package media.musicflow.remote;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.util.LruCache;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.Proxy;
import java.net.URL;
import java.net.URLEncoder;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Single independent artwork worker, 2 MiB RAM cache, no disk cache. */
final class ArtworkLoader {
    interface Result { void accept(Bitmap value); }
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private final LruCache<String,Bitmap> cache=new LruCache<String,Bitmap>(2*1024*1024){
        @Override protected int sizeOf(String key,Bitmap value){return value.getAllocationByteCount();}
    };
    private volatile boolean closed;
    private volatile HttpURLConnection active;
    private static String cacheKey(String origin,String cover){
        String publicUrl=Endpoint.artworkUrl(cover);
        return publicUrl.isEmpty()?origin+"|"+cover:publicUrl;
    }
    Bitmap cached(String origin,String cover){return !Endpoint.validArtworkKey(cover)?null:cache.get(cacheKey(origin,cover));}
    void load(String origin,String key,String cover,Result callback){
        if(closed)return;
        worker.execute(()->{
            Bitmap bitmap=cached(origin,cover);
            if(bitmap==null&&!closed&&Endpoint.validArtworkKey(cover)){
                String publicUrl=Endpoint.artworkUrl(cover);
                if(!publicUrl.isEmpty())bitmap=download(publicUrl,null,null);
                // Browser-only keys and unavailable public CDN: use the existing paired Mac artwork endpoint.
                if(bitmap==null&&!closed&&Endpoint.validKey(key)){
                    try{bitmap=download(Endpoint.normalize(origin)+"/api/cover",key,URLEncoder.encode(cover,"UTF-8"));}catch(Exception ignored){}
                }
            }
            if(!closed&&bitmap!=null)cache.put(cacheKey(origin,cover),bitmap);
            if(!closed)callback.accept(bitmap);
        });
    }
    private Bitmap download(String url,String localKey,String encodedCover){
        HttpURLConnection c=null;
        try{
            c=(HttpURLConnection)new URL(url).openConnection(Proxy.NO_PROXY);active=c;
            if(closed)return null;
            c.setInstanceFollowRedirects(false);c.setConnectTimeout(2000);c.setReadTimeout(3000);c.setUseCaches(false);
            c.setRequestProperty("Accept","image/*");c.setRequestProperty("Cookie","");
            if(localKey!=null){c.setRequestProperty("Authorization","Bearer "+localKey);c.setRequestProperty("X-MusicFlow-Cover-Key",encodedCover);}
            if(c.getResponseCode()!=200)return null;
            String mime=c.getContentType();
            if(mime==null||!mime.toLowerCase(java.util.Locale.ROOT).startsWith("image/")||c.getContentLengthLong()>2097152)return null;
            byte[] data;
            try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
                byte[] buffer=new byte[8192];int count;
                while((count=in.read(buffer))!=-1){if(closed||out.size()+count>2097152)return null;out.write(buffer,0,count);}
                data=out.toByteArray();
            }
            BitmapFactory.Options bounds=new BitmapFactory.Options();bounds.inJustDecodeBounds=true;
            BitmapFactory.decodeByteArray(data,0,data.length,bounds);
            if(bounds.outWidth<=0||bounds.outHeight<=0||bounds.outWidth>4096||bounds.outHeight>4096)return null;
            BitmapFactory.Options opts=new BitmapFactory.Options();opts.inPreferredConfig=Bitmap.Config.ARGB_8888;
            opts.inSampleSize=1;while(Math.max(bounds.outWidth,bounds.outHeight)/opts.inSampleSize>512)opts.inSampleSize*=2;
            Bitmap b=BitmapFactory.decodeByteArray(data,0,data.length,opts);
            if(b==null)return null;
            int side=Math.max(b.getWidth(),b.getHeight());
            if(side>256){Bitmap scaled=Bitmap.createScaledBitmap(b,Math.max(1,b.getWidth()*256/side),Math.max(1,b.getHeight()*256/side),true);if(scaled!=b)b.recycle();b=scaled;}
            return b;
        }catch(Exception e){return null;}finally{active=null;if(c!=null)c.disconnect();}
    }
    void close(){closed=true;HttpURLConnection c=active;if(c!=null)c.disconnect();worker.shutdownNow();cache.evictAll();}
}
