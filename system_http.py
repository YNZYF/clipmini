"""HTTPS transport for the Windows desktop. Follow Internet Options, not a custom proxy."""
from contextlib import ExitStack
import ctypes as c
from ctypes import wintypes as w
from urllib.parse import urlsplit
from urllib.error import HTTPError

AGENT = "Lennycopy/1.1.1 (Windows; Clipmini)"
MAX_RESPONSE = 2_000_000


def exchange(url, token, body):
    # The caller has already validated the paired Worker origin.
    host = urlsplit(url)
    if host.scheme != "https" or host.path != "/v1/notes" or host.port is not None:
        raise ValueError("Invalid sync endpoint")
    lib = c.WinDLL("wininet", use_last_error=True)
    ptr, string, dword, flag = c.c_void_p, c.c_wchar_p, w.DWORD, w.BOOL

    def api(name, result, *args):
        func = getattr(lib, name)
        func.argtypes, func.restype = args, result
        return func

    start = api("InternetOpenW", ptr, string, dword, string, string, dword)
    connect = api("InternetConnectW", ptr, ptr, string, w.WORD, string, string, dword, dword, c.c_size_t)
    open_req = api("HttpOpenRequestW", ptr, ptr, string, string, string, string, ptr, dword, c.c_size_t)
    option = api("InternetSetOptionW", flag, ptr, dword, ptr, dword)
    send = api("HttpSendRequestW", flag, ptr, string, dword, ptr, dword)
    query = api("HttpQueryInfoW", flag, ptr, dword, ptr, ptr, ptr)
    read = api("InternetReadFile", flag, ptr, ptr, dword, ptr)
    close = api("InternetCloseHandle", flag, ptr)

    def checked(value):
        if not value:
            raise c.WinError(c.get_last_error())
        return value

    with ExitStack() as stack:
        def handle(value):
            stack.callback(close, checked(value))
            return value

        session = handle(start(AGENT, 0, None, None, 0))
        timeout = dword(12000)
        for key in (2, 5, 6):  # connect, send, receive
            checked(option(session, key, c.byref(timeout), c.sizeof(timeout)))
        connection = handle(connect(session, host.hostname, 443, None, None, 3, 0, 0))
        # Reload over TLS. Never cache, redirect a bearer token, show UI, use cookies
        # or send ambient credentials. Keep certificate and hostname validation on.
        flags = (0x80000000 | 0x00800000 | 0x04000000 | 0x00200000 |
                 0x00000200 | 0x00080000 | 0x00040000)
        req = handle(open_req(connection, "GET" if body is None else "PUT", host.path,
                              None, None, None, flags, 0))
        headers = ("Content-Type: application/json\r\nAccept: application/json\r\n"
                   "Accept-Encoding: identity\r\nCache-Control: no-cache\r\n")
        if token is not None:
            headers = f"Authorization: Bearer {token}\r\n" + headers
        checked(send(req, headers, len(headers), body, len(body or b"")))
        status = dword()
        size = dword(c.sizeof(status))
        checked(query(req, 19 | 0x20000000, c.byref(status), c.byref(size), None))
        if status.value != 200:
            raise HTTPError(url, status.value, "Sync request failed", {}, None)
        out, block, count = bytearray(), c.create_string_buffer(65536), dword()
        while True:
            checked(read(req, block, len(block), c.byref(count)))
            if not count.value:
                return bytes(out)
            out.extend(block.raw[:count.value])
            if len(out) > MAX_RESPONSE:
                raise OverflowError
