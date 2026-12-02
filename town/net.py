"""Where the page is served, and who is asking (standard library).

Since 6.6 the page is on the network unless started with --local: other devices can open it and watch. Three
questions are answered here, each by a plain function:

  - Is a request addressed to this computer? (`addressed`) A website that wants to get at the page from inside a
    visitor's browser points a name of its own at this computer; its requests then carry that name and are turned
    away. An IP address, `localhost`, this computer's own names and names that exist on a home network only pass.
  - Does a request come from this computer itself? (`near`) Only then may it change things, unless the town was
    opened to every device.
  - Under which addresses do other devices find the page? (`addresses`)
"""

from __future__ import annotations

import ipaddress
import socket
import time


def name_in(header: str) -> str:
    """The name or address in a Host header, without its port, in small letters ("" when there is none)."""
    host = (header or "").strip().lower()
    if host.startswith("["):                       # [IPv6]:port
        return host[1:host.find("]")] if "]" in host else ""
    return host.rsplit(":", 1)[0] if host.count(":") == 1 else host


# Endings no website can have: they are set aside for names that a network gives its own machines (RFC 6762: .local,
# what devices call each other without anyone's help; RFC 8375: .home.arpa; .internal, set aside by ICANN in 2024).
# Whoever points such a name at this computer is on the same network already.
HOME_ENDINGS = (".local", ".home.arpa", ".internal")


def addressed(header: str, names=()) -> bool:
    """Is a request with this Host header meant for this computer? An IP address with any port, `localhost`, one of
    `names` (this computer's own, and those its owner named), or a name with an ending that only a home network gives
    (a container doesn't know what the machine it runs on is called, and `nas.local` should work there too). Any IP
    address is fine: a container or a router changes the address and port a request arrives at, but not what the
    browser was told to ask for."""
    name = name_in(header)
    if not name:
        return False
    if _ip(name) is not None:
        return True
    return name == "localhost" or name in names or (name.endswith(HOME_ENDINGS) and not name.startswith("."))


def own_names() -> set:
    """The names this computer goes by on a home network: its host name, that name's first part, and both with
    `.local` (how devices on the same network usually find each other)."""
    try:
        full = socket.gethostname().strip().lower().rstrip(".")
    except OSError:
        full = ""
    out = set()
    for name in (full, full.split(".")[0]):
        if name and name != "localhost":
            out |= {name, name + ".local"}
    return out


def _ip(text):
    try:
        ip = ipaddress.ip_address(str(text).split("%")[0])        # (without the %zone of a link-local address: Python 3.8 can't read one)
    except ValueError:
        return None
    return ip.ipv4_mapped or ip if ip.version == 6 else ip


def near(client: str, here: str = "") -> bool:
    """Does a request come from this computer itself? `client` is where it came from, `here` the address of this
    computer it arrived at. From a loopback address it does; and so does one that came from the very address it
    arrived at (the page opened on this computer under its network address). Nobody else can claim either: an
    answer to a made-up sender would never reach them."""
    a, b = _ip(client), _ip(here)
    if a is None:
        return False
    return a.is_loopback or (b is not None and a == b)


_found = ([], 0.0)       # the addresses found last, and when


def addresses(fresh: bool = False) -> list:
    """This computer's addresses on its networks, the one its traffic usually leaves by first. Nothing is sent to
    find them out: a UDP socket is only told where it would send. They are looked up at most twice a minute (a page
    asks whenever it is opened), and this computer's name is asked for its address only when that found nothing: on
    some systems that question takes seconds."""
    global _found
    if not fresh and _found[1] and time.monotonic() - _found[1] < 30:
        return list(_found[0])
    found = []
    for target in ("192.0.2.1", "10.255.255.255", "192.168.255.255"):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.connect((target, 9))
                ip = s.getsockname()[0]
            finally:
                s.close()
        except OSError:
            continue
        if ip and not ip.startswith("127.") and ip != "0.0.0.0" and ip not in found:
            found.append(ip)
    if not found:
        try:
            for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                ip = info[4][0]
                if not ip.startswith("127.") and ip not in found:
                    found.append(ip)
        except OSError:
            pass
    _found = (found, time.monotonic())
    return list(found)
