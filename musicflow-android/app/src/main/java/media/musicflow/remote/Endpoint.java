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
    static boolean sameOrigin(String origin,String url) {
        try {
            URI a=URI.create(origin), b=URI.create(url);
            return a.getScheme().equals(b.getScheme()) && a.getHost().equals(b.getHost()) && a.getPort()==b.getPort() && b.getUserInfo()==null;
        } catch(RuntimeException e) { return false; }
    }
}
