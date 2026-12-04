package media.musicflow.remote;
public class EndpointTest {
    static void reject(String s){try{Endpoint.normalize(s);throw new AssertionError(s);}catch(IllegalArgumentException expected){}}
    public static void main(String[] args){
        if(!Endpoint.normalize("192.168.0.3").equals("http://192.168.0.3:8765"))throw new AssertionError();
        if(!Endpoint.normalize("http://10.0.0.2:1234/").equals("http://10.0.0.2:1234"))throw new AssertionError();
        for(String s:new String[]{"8.8.8.8","https://192.168.0.3","192.168.0.3:99999","http://192.168.0.3/a","http://192.168.0.3@evil.test","192.168.0.300","172.32.0.1","192.168.01.2","http://192.168.0.3/?key=abc"})reject(s);
        if(!Endpoint.sameOrigin("http://192.168.0.3:8765","http://192.168.0.3:8765/api/status"))throw new AssertionError();
        if(Endpoint.sameOrigin("http://192.168.0.3:8765","http://192.168.0.3:80/api/status"))throw new AssertionError();
        if(!Endpoint.validKey("0123456789abcdef0123456789abcdef")||Endpoint.validKey("bad"))throw new AssertionError();
        String key="0123456789abcdef0123456789abcdef";
        var pair=Endpoint.parseLink("  http://192.168.0.3:8765/#"+key+"  ");
        if(!pair.origin.equals("http://192.168.0.3:8765")||!pair.key.equals(key))throw new AssertionError("full link");
        for(String invalid:new String[]{"","192.168.0.3","http://192.168.0.3:8765/","http://192.168.0.3:8765/#bad","http://8.8.8.8/#"+key,"http://192.168.0.3/#"+key+"#extra","http://192.168.0.3/?key="+key}){
            try{Endpoint.parseLink(invalid);throw new AssertionError("accepted invalid link");}catch(IllegalArgumentException expected){}
        }
        String cover="https://avatars.yandex.net/get-music-content/1234/abc.a.123-2/200x200";
        var image=java.util.Map.of("Accept","image/avif,image/webp,image/*,*/*;q=0.8");
        if(!Endpoint.isPublicCover(cover,"GET",false,image))throw new AssertionError("public cover");
        if(!Endpoint.isPublicCover(cover.replace("avatars.yandex.net","avatars.mds.yandex.net"),"GET",false,java.util.Map.of("Sec-Fetch-Dest","image")))throw new AssertionError("CDN alias");
        for(String invalid:new String[]{cover.replace("https:","http:"),cover.replace("avatars.yandex.net","avatars.yandex.net.evil.test"),cover.replace("avatars.yandex.net","avatars.yandex.net@evil.test"),cover.replace("avatars.yandex.net","avatars.yandex.net:444"),cover+"?key=secret",cover+"#secret",cover.replace("abc.a.123-2","%2e%2e"),cover.replace("/get-music-content/","/get-other-content/")}){
            if(Endpoint.isPublicCover(invalid,"GET",false,image))throw new AssertionError("Unexpected external resource: "+invalid);
        }
        if(Endpoint.isPublicCover(cover,"POST",false,image)||Endpoint.isPublicCover(cover,"GET",true,image)||
           Endpoint.isPublicCover(cover,"GET",false,java.util.Map.of("Accept","text/html"))||
           Endpoint.isPublicCover(cover,"GET",false,java.util.Map.of("Accept","image/png","Sec-Fetch-Dest","script"))||
           Endpoint.isPublicCover(cover,"GET",false,java.util.Map.of("Accept","image/png","Authorization","Bearer secret"))||
           Endpoint.isPublicCover(cover,"GET",false,java.util.Map.of("Accept","image/png","Cookie","secret=x")))throw new AssertionError("cover request isolation");
        String third=cover.replace("avatars.yandex.net","music-avatars.music.yandex.net");
        if(!Endpoint.isPublicCover(third,"GET",false,image))throw new AssertionError("Music CDN");
        if(!Endpoint.artworkUrl(third).endsWith("/400x400")||!Endpoint.artworkUrl(third).contains("music-avatars.music.yandex.net"))throw new AssertionError("native artwork size");
        if(!Endpoint.validArtworkKey("browser:0000001234"))throw new AssertionError("browser cover");
        for(String invalid:new String[]{"",third+"?key=secret",third.replace("https:","http:"),third.replace("music-avatars.music.yandex.net","evil.test"),third+"#secret","browser:1234"})if(Endpoint.validArtworkKey(invalid)||!Endpoint.artworkUrl(invalid).isEmpty())throw new AssertionError("unsafe artwork URL");
        System.out.println("Endpoint tests passed");
    }
}
