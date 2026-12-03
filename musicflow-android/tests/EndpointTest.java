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
        var pair=Endpoint.parse("http://192.168.0.3:8765/#"+key,"","","");
        if(!pair.origin.equals("http://192.168.0.3:8765")||!pair.key.equals(key))throw new AssertionError("full link");
        if(!Endpoint.parse("192.168.0.3"," "+key+" ","","").key.equals(key))throw new AssertionError("separate key");
        if(!Endpoint.parse("192.168.0.3","",pair.origin,key).key.equals(key))throw new AssertionError("stored key");
        try{Endpoint.parse("192.168.0.3/#"+key,"ffffffffffffffffffffffffffffffff","","");throw new AssertionError("mismatch");}catch(IllegalArgumentException expected){}
        try{Endpoint.parse("192.168.0.4","",pair.origin,key);throw new AssertionError("reuse on other host");}catch(IllegalArgumentException expected){}
        System.out.println("Endpoint tests passed");
    }
}
