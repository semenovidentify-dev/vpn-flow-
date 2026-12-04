package media.musicflow.remote;
import java.net.URI;
import java.util.regex.Pattern;

final class Endpoint {
    private static final Pattern KEY = Pattern.compile("[a-f0-9]{32}");
    static boolean validKey(String key) { return key != null && KEY.matcher(key).matches(); }
    static String normalize(String input) {
        if (input == null) throw new IllegalArgumentException("Введите адрес Mac");
        String value = input.trim();
        if (!value.contains("://")) value = "http://" + value;
        URI uri = URI.create(value);
        String host = uri.getHost();
        if (!"http".equals(uri.getScheme()) || host == null || uri.getUserInfo()!=null || uri.getQuery()!=null || uri.getFragment()!=null || !(uri.getPath().isEmpty() || "/".equals(uri.getPath())))
            throw new IllegalArgumentException("Нужен локальный HTTP-адрес");
        String[] parts = host.split("\\.", -1);
        if(parts.length!=4) throw new IllegalArgumentException("Введите локальный IPv4");
        int[] octets = new int[4];
        for(int i=0;i<4;i++) {
            if(!parts[i].matches("0|[1-9][0-9]{0,2}")) throw new IllegalArgumentException("Неверный IP");
            octets[i]=Integer.parseInt(parts[i]);
            if(octets[i]>255) throw new IllegalArgumentException("Неверный IP");
        }
        if(!(octets[0]==10 || (octets[0]==172 && octets[1]>=16 && octets[1]<=31) || (octets[0]==192 && octets[1]==168)))
            throw new IllegalArgumentException("Только адрес домашней сети");
        int port=uri.getPort()==-1?8765:uri.getPort();
        if(port<1||port>65535) throw new IllegalArgumentException("Неверный порт");
        return "http://"+host+":"+port;
    }
    static final class Pairing {
        final String origin,key;
        Pairing(String origin,String key){this.origin=origin;this.key=key;}
    }
    static Pairing parseLink(String input){
        String raw=input==null?"":input.trim();
        if(raw.isEmpty())throw new IllegalArgumentException("Вставь ссылку на пульт из MusicFlow на Mac");
        int hash=raw.indexOf('#');
        if(hash<0)throw new IllegalArgumentException("Ссылка неполная. Скопируй её из MusicFlow на Mac, а не из адресной строки открытого пульта.");
        String secret=raw.substring(hash+1);
        if(!validKey(secret))throw new IllegalArgumentException("Неверная ссылка: код подключения отсутствует или повреждён");
        try{return new Pairing(normalize(raw.substring(0,hash)),secret);}
        catch(IllegalArgumentException e){throw new IllegalArgumentException("Неверный локальный адрес в ссылке");}
    }
    // Public Yandex Music thumbnails only; never allow an external document or arbitrary API.
    static boolean isPublicCover(String url,String method,boolean mainFrame,java.util.Map<String,String> headers) {
        if(mainFrame || !"GET".equals(method) || headers==null)return false;
        try{
            URI u=URI.create(url);
            String h=u.getHost();
            if(!"https".equals(u.getScheme()) || !("avatars.yandex.net".equals(h)||"avatars.mds.yandex.net".equals(h)||"music-avatars.music.yandex.net".equals(h)) ||
                (u.getPort()!=-1&&u.getPort()!=443)||u.getUserInfo()!=null||u.getRawQuery()!=null||u.getRawFragment()!=null)return false;
            if(!u.getRawPath().matches("/get-music-content/[0-9]+/[a-zA-Z0-9._-]+/([0-9]{2,4}x[0-9]{2,4}|orig)"))return false;
            String dest="",accept="";
            for(var header:headers.entrySet()){
                if("Authorization".equalsIgnoreCase(header.getKey())||"Cookie".equalsIgnoreCase(header.getKey()))return false;
                if("Sec-Fetch-Dest".equalsIgnoreCase(header.getKey()))dest=header.getValue();
                if("Accept".equalsIgnoreCase(header.getKey()))accept=header.getValue();
            }
            return "image".equals(dest)||(dest.isEmpty()&&accept.toLowerCase(java.util.Locale.ROOT).contains("image/"));
        }catch(RuntimeException e){return false;}
    }
    // The adapter uses canonical 400x400 CDN URLs. Never rewrite an untrusted source.
    static String artworkUrl(String source){
        if(source==null||!isPublicCover(source,"GET",false,java.util.Map.of("Accept","image/*")))return "";
        return source.substring(0,source.lastIndexOf('/')+1)+"400x400";
    }
    static boolean validArtworkKey(String source){
        return source!=null&&(!artworkUrl(source).isEmpty()||source.matches("browser:[0-9]{10}"));
    }
    static boolean sameOrigin(String origin,String url) {
        try {
            URI a=URI.create(origin), b=URI.create(url);
            return a.getScheme().equals(b.getScheme()) && a.getHost().equals(b.getHost()) && a.getPort()==b.getPort() && b.getUserInfo()==null;
        } catch(RuntimeException e) { return false; }
    }
}
