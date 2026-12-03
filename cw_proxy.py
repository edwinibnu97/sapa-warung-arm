"""Shared egress-proxy patch for the Cyberwave SDK on this VM.

The VM reaches the internet through an HTTP egress proxy (HTTPS_PROXY env).
The cyberwave SDK's REST client uses urllib3.PoolManager directly, which
does NOT read proxy env vars — without this patch the TLS handshake fails
with SSL WRONG_VERSION_NUMBER. Import this module before constructing
Cyberwave(). TLS verification uses the OS CA bundle, which trusts the
egress MITM CA.
"""
import os

import urllib3

_proxy_url = (
    os.environ.get("HTTPS_PROXY")
    or os.environ.get("https_proxy")
    or os.environ.get("HTTP_PROXY")
    or os.environ.get("http_proxy")
)
if _proxy_url:
    def _proxied_pool_manager(**kwargs):
        return urllib3.ProxyManager(_proxy_url, **kwargs)

    urllib3.PoolManager = _proxied_pool_manager
    print(f"egress proxy active: {_proxy_url.split('@')[-1]}", flush=True)

    # MQTT: the SDK's paho client also connects directly (mqtt.cyberwave.com:8883)
    # and fails the same way. paho supports HTTP proxies via PySocks, but the
    # SDK never calls proxy_set — so wrap paho Client.__init__ to enable it
    # for every MQTT client created in this process.
    try:
        from urllib.parse import urlsplit

        import socks
        import paho.mqtt.client as _paho_client

        _parts = urlsplit(_proxy_url)
        _orig_paho_init = _paho_client.Client.__init__

        def _paho_init_with_proxy(self, *args, **kwargs):
            _orig_paho_init(self, *args, **kwargs)
            self.proxy_set(
                proxy_type=socks.HTTP,
                proxy_addr=_parts.hostname,
                proxy_port=_parts.port or 3128,
                proxy_username=_parts.username,
                proxy_password=_parts.password,
            )

        _paho_client.Client.__init__ = _paho_init_with_proxy
        print(f"mqtt proxy active: {_parts.hostname}:{_parts.port or 3128}", flush=True)
    except Exception as _e:  # PySocks missing etc. — REST still works
        print(f"mqtt proxy NOT configured ({_e}); MQTT will fail", flush=True)
