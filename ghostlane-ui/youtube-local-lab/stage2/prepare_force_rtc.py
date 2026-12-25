#!/usr/bin/env python3
"""Lab-only route isolation: authenticated per-flow RTC route that cannot use direct rules.
Apply after reviewed 352 native overlays, exact anchors fail closed.
"""
from pathlib import Path
import sys
def one(s,a,b):
    assert s.count(a)==1,(a[:120],s.count(a))
    return s.replace(a,b,1)
def apply(root):
    sp=root/'olc/olc-client/src/socks.rs';s=sp.read_text()
    s=one(s,'''pub async fn handshake<S>(conn: &mut S, user: &str, pass: &str) -> Result<(), SocksError>
where
    S: AsyncRead + AsyncWrite + Unpin,
{''','''pub async fn handshake<S>(conn: &mut S, user: &str, pass: &str) -> Result<(), SocksError>
where
    S: AsyncRead + AsyncWrite + Unpin,
{
    handshake_route(conn,user,pass,false).await.map(|_| ())
}

// Reserved per-run login, activated only by an explicitly configured local
// experiment. Default configured logins never accept the alternate username.
fn force_rtc_login_enabled(user: &str, pass: &str) -> bool {
    !pass.is_empty() && user.strip_prefix("obd-ytrtc-v1-").is_some_and(|tail|
        tail.len()==32 && tail.bytes().all(|b| b.is_ascii_hexdigit()))
}
async fn handshake_route<S>(conn: &mut S,user: &str,pass: &str,allow_force: bool) -> Result<bool,SocksError>
where S: AsyncRead + AsyncWrite + Unpin {
''')
    s=one(s,'''return write(conn, &[VERSION, 0], "write socks5 auth").await;''','''return write(conn, &[VERSION, 0], "write socks5 auth").await.map(|_| false);''')
    s=one(s,'''    if !(user_ok & pass_ok) {''','''    let force = allow_force && force_rtc_login_enabled(user,pass)
        && got_user.strip_suffix(b"-force").is_some_and(|base| constant_time_eq(base,user.as_bytes()));
    if !((user_ok | force) & pass_ok) {''')
    s=one(s,'''    write(conn, &[1, 0], "write socks5 auth success").await
}''','''    write(conn, &[1, 0], "write socks5 auth success").await.map(|_| force)
}''')
    s=one(s,'''            handshake(&mut conn, &self.cfg.socks_user, &self.cfg.socks_pass).await?;
            read_request(&mut conn, self.cfg.udp_disabled).await''','''            let force=handshake_route(&mut conn,&self.cfg.socks_user,&self.cfg.socks_pass,
                force_rtc_login_enabled(&self.cfg.socks_user,&self.cfg.socks_pass)).await?;
            let req=read_request(&mut conn,self.cfg.udp_disabled).await?;
            Ok::<_,SocksError>((req,force))''')
    s=one(s,'''        let req = match negotiated {
            Ok(Ok(req)) => req,''','''        let (req, force) = match negotiated {
            Ok(Ok(result)) => result,''')
    s=one(s,'''        match req.cmd {
            cmd::UDP_ASSOCIATE => Box::pin(self.udp_associate(conn, req)).await,
            cmd::FWD_UDP => Box::pin(self.fwd_udp(conn, req)).await,
            _ => self.serve_connect(conn, req).await,
        }''','''        match req.cmd {
            cmd::UDP_ASSOCIATE => Box::pin(self.udp_associate_routed(conn, req, force)).await,
            cmd::FWD_UDP => Box::pin(self.fwd_udp_routed(conn, req, force)).await,
            _ => self.serve_connect_routed(conn, req, force).await,
        }''')
    s=one(s,'''    async fn serve_connect(self: &Arc<Self>, conn: TcpStream, req: Request) {
        let job''','''    #[cfg(test)]
    async fn serve_connect(self: &Arc<Self>, conn: TcpStream, req: Request) {
        self.serve_connect_routed(conn,req,false).await
    }
    async fn serve_connect_routed(self: &Arc<Self>,conn: TcpStream, req: Request, force: bool) {
        let job''')
    s=one(s,'''        match classify(self.rules.as_ref(), &host_text(&job.host)) {''','''        if force { self.tunnel_when_ready(conn,job).await; return; }
        match classify(self.rules.as_ref(), &host_text(&job.host)) {''')
    # Explicit fixture with wrong password and wrong prefix, no network/production.
    s+='''

#[cfg(test)]
mod obhodus_force_rtc_tests {
    use super::*;
    use tokio::io::{AsyncReadExt,AsyncWriteExt,duplex};
    async fn login(base:&str, pass:&str, supplied:&str, supplied_pass:&str, allow:bool) -> Result<bool,SocksError> {
        let (mut client,mut server)=duplex(512);
        let b=base.to_owned();let p=pass.to_owned();
        let task=tokio::spawn(async move{handshake_route(&mut server,&b,&p,allow).await});
        client.write_all(&[5,1,2]).await.unwrap();
        let mut r=[0u8;2];client.read_exact(&mut r).await.unwrap();
        let mut auth=vec![1,supplied.len() as u8];auth.extend_from_slice(supplied.as_bytes());
        auth.push(supplied_pass.len() as u8);auth.extend_from_slice(supplied_pass.as_bytes());
        client.write_all(&auth).await.unwrap();client.read_exact(&mut r).await.unwrap();
        task.await.unwrap()
    }
    #[tokio::test]
    async fn scoped_force_login_authentication() {
        let u="obd-ytrtc-v1-0123456789abcdef0123456789abcdef";
        let force=format!("{u}-force");
        assert!(!login(u,"secret",u,"secret",true).await.unwrap());
        assert!(login(u,"secret",&force,"secret",true).await.unwrap());
        assert!(login(u,"secret",&force,"bad",true).await.is_err());
        assert!(login(u,"secret",&force,"secret",false).await.is_err());
        assert!(login("ordinary","secret","ordinary-force","secret",true).await.is_err());
    }
}
'''
    up=root/'olc/olc-client/src/udp.rs';u=up.read_text()
    u=one(u,'''async fn prepare_udp(&self) -> bool {''','''async fn prepare_udp(&self, force: bool) -> bool {''')
    u=one(u,'''        self.rules.is_some() || self.wait_session().await.is_ok()''','''        (!force && self.rules.is_some()) || self.wait_session().await.is_ok()''')
    u=one(u,'''    pub(crate) async fn udp_associate(self: &Arc<Self>, mut conn: TcpStream, req: Request) {''','''    #[cfg(test)]
    pub(crate) async fn udp_associate(self: &Arc<Self>, conn: TcpStream, req: Request) {
        self.udp_associate_routed(conn,req,false).await
    }
    pub(crate) async fn udp_associate_routed(self: &Arc<Self>, mut conn: TcpStream, req: Request, force: bool) {''')
    u=one(u,'''    pub(crate) async fn fwd_udp(self: &Arc<Self>, mut conn: TcpStream, req: Request) {''','''    #[cfg(test)]
    pub(crate) async fn fwd_udp(self: &Arc<Self>, conn: TcpStream, req: Request) {
        self.fwd_udp_routed(conn,req,false).await
    }
    pub(crate) async fn fwd_udp_routed(self: &Arc<Self>, mut conn: TcpStream, req: Request, force: bool) {''')
    assert u.count("self.prepare_udp().await")==2
    u=u.replace("self.prepare_udp().await","self.prepare_udp(force).await")
    u=one(u,'''self.forward(owner, src, &reply, &dg, &assoc).await;''','''self.forward(owner, src, &reply, &dg, &assoc, force).await;''')
    u=one(u,'''self.forward(owner, peer, &reply, &dg, &assoc).await;''','''self.forward(owner, peer, &reply, &dg, &assoc, force).await;''')
    u=one(u,'''        assoc: &CancellationToken,
    ) {
        if self.try_dns_direct(reply, dg, assoc) || self.try_dns_over_stream(reply, dg, assoc) {
            return;
        }
        if self.try_direct_udp(owner, client, reply, dg, assoc).await {''','''        assoc: &CancellationToken,
        force: bool,
    ) {
        // The forced lane can use only a DNS query through the RTC stream,
        // never the physical resolver ring or direct UDP sockets.
        if (!force && self.try_dns_direct(reply,dg,assoc)) || self.try_dns_over_stream(reply,dg,assoc) {
            return;
        }
        if !force && self.try_direct_udp(owner,client,reply,dg,assoc).await {''')
    sp.write_text(s);up.write_text(u)
    print("AUTHENTICATED FORCE RTC SOURCE OVERLAY PASS")
if __name__=="__main__":
    assert len(sys.argv)==2 and not sys.flags.optimize
    apply(Path(sys.argv[1]))
