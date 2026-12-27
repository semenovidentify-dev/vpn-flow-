"""Last native overlay after typed program and media probe. No ABI or strategy changes."""
from pathlib import Path
import hashlib,sys
assert not sys.flags.optimize
root=Path(sys.argv[1])
def replace(name, edits):
    f=root/name
    s=f.read_text()
    for a,b,n in edits:
        assert s.count(a)==n,(name,a,s.count(a))
        s=s.replace(a,b)
    f.write_text(s)
def digest(name):
    return hashlib.sha256((root/name).read_bytes()).hexdigest()

# Reviewed hufrea/byedpi 97bdf6b..306b65d4, MIT. Preserve the existing
# per-file pin and Android adapter. Require byte identity for packets.c.
assert digest('packets.c')=='e06a49ec17dfb3b3591547898243f25da40b7f9dfc43ab40f860506cb12f841e'
replace('packets.c',[
    ('if (ks_offs + 4 + g_sz > n)', 'if (g_offs + 4 + g_sz > n)',2),
    ('    \n    const char *h_end = l_end - 1;', '''
    if (l_end <= host) {
        return 0;
    }
    const char *h_end = l_end - 1;''',1)])
assert digest('packets.c')=='5b6a753ccdc8af147d63b41225a124ef8d17b04255e221aa22d385478ecabbbc'

# No callback for a new event after the guard has been revoked, including
# established TCP, queued writes, accept, timer and connect completion.
# Idle cancellation still wakes epoll via the original eventfd + join.
replace('conev.c',[
    ('#include "conev.h"', '#include "conev.h"\n#include "wifi_egress.h"',1),
    ('        int ret = (*val->cb)(pool, val, etype);',
     '        if (!obhodus_wifi_live()) break;\n        int ret = (*val->cb)(pool, val, etype);',1)])
assert digest('proxy.c')=='d45cde426fbd6a1d0263b4c99a494843ff70323e37d76157a5ad4d97aa7a847e'
replace('proxy.c',[
    # Preserve the earlier length rejection. Reject unsupported address types
    # explicitly as in upstream without adding any address logging.
    ('                addr->in6.sin6_addr = r->dst.i6.ip;\n            }\n    }',
     '''                addr->in6.sin6_addr = r->dst.i6.ip;
            }
            break;
        default:
            return -S_ER_ATP;
    }''',1),
    ('    while (1) {\n        socklen_t len = sizeof(client);',
     '    while (obhodus_wifi_live()) {\n        socklen_t len = sizeof(client);',1),
    ('        if (n < 0 ) return -1;\n    \x20\x20\x20\x20\n        ssize_t sn = tcp_send_hook',
     '        if (n < 0 || !obhodus_wifi_live()) return -1;\n\n        ssize_t sn = tcp_send_hook',1)])
print("DPI_368_REVOKE_AND_PARSER",*(digest(n) for n in ('conev.c','proxy.c','packets.c')))
replace('dpi_session.c',[
    ('#include "dpi_session.h"', '#include "dpi_session.h"\n#ifdef __ANDROID__\n#include <sys/prctl.h>\n#endif',1),
    ('    struct dpi_session *s=ptr;', '''    struct dpi_session *s=ptr;
#ifdef __ANDROID__
    // Fixed label for the export-only thread breakdown. Never includes a host.
    (void)prctl(PR_SET_NAME, "obhodus-dpi", 0, 0, 0);
#endif''',1)])
