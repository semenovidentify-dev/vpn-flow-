package media.semenov.salesflow.remote;
public class PairingTargetTest {
    private static final String TOKEN="a".repeat(43);
    private static void reject(String address,String token) throws Exception {
        try{new PairingTarget(address,token);}catch(Exception expected){return;}
        throw new AssertionError("Invalid pairing accepted");
    }
    public static void main(String[] args) throws Exception {
        PairingTarget a=new PairingTarget("https://mac.example/",TOKEN);
        if(!a.same(new PairingTarget("https://mac.example",TOKEN)))throw new AssertionError();
        if(a.same(new PairingTarget("https://other.example",TOKEN)))throw new AssertionError();
        if(a.same(new PairingTarget("https://mac.example","b".repeat(43))))throw new AssertionError();
        for(String url:new String[]{"http://mac.example","https://user@mac.example","https://mac.example/path","https://mac.example?x=1","https://mac.example#x","https://mac.example:99999","https://mac.example:0","https:///","https://mac.example//"})reject(url,TOKEN);
        reject("https://mac.example","short");
        System.out.println("Pairing target validation passed");
    }
}
