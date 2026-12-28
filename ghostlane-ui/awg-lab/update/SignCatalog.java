import java.nio.file.*;
import java.security.*;
import java.util.Base64;
class SignCatalog {
 public static void main(String[] args) throws Exception {
  if(args.length!=4)throw new IllegalArgumentException("keystore alias payload output");
  char[] password=System.getenv("TEMP_SIGNING_PASSWORD").toCharArray();
  try{
   KeyStore ks=KeyStore.getInstance("PKCS12");
   try(var in=Files.newInputStream(Path.of(args[0]))){ks.load(in,password);}
   PrivateKey key=(PrivateKey)ks.getKey(args[1],password);
   if(!"RSA".equals(key.getAlgorithm()))throw new IllegalArgumentException("RSA required");
   byte[] payload=Files.readAllBytes(Path.of(args[2]));
   if(payload.length>16*1024)throw new IllegalArgumentException("catalog too large");
   Signature signature=Signature.getInstance("SHA256withRSA");
   signature.initSign(key);signature.update(payload);
   String encoded=Base64.getEncoder().encodeToString(signature.sign());
   try(var out=Files.newOutputStream(Path.of(args[3]))){
    out.write(payload);out.write(("signature="+encoded+"\n").getBytes(java.nio.charset.StandardCharsets.US_ASCII));
   }
  }finally{java.util.Arrays.fill(password,'\0');}
 }
}
