package media.semenov.salesflow.remote;

import java.net.URI;
import java.util.Objects;

/** Explicitly selected HTTPS origin; no path, userinfo, or redirect. */
final class PairingTarget {
    final String origin, token;
    PairingTarget(String address, String secret) throws Exception {
        URI u=new URI(address.trim());
        if (!"https".equals(u.getScheme()) || u.getHost()==null || u.getUserInfo()!=null
            || u.getQuery()!=null || u.getFragment()!=null
            || !(u.getPath().isEmpty() || "/".equals(u.getPath()))
            || (u.getPort()!=-1 && (u.getPort()<1 || u.getPort()>65535))
            || !secret.trim().matches("[A-Za-z0-9_-]{43,100}"))
            throw new IllegalArgumentException("Invalid pairing");
        origin=u.toString().replaceFirst("/$","");
        token=secret.trim();
    }
    boolean same(PairingTarget other){
        return other!=null && origin.equals(other.origin) && token.equals(other.token);
    }
}
