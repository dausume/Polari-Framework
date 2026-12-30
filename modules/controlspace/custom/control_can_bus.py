"""
@module controlspace.custom.control_can_bus

cs-11 (CONTROL_SPACE_PLAN): WHAT CARRIES THE FRAMES between a gateway and its drive units. Dustin 2026-12-27: "the
simReal and Real should be as similar as is feasible so it can act as an effective means of testing". So there is
ONE bus class, over a socket, and the same bytes on it in both cases:

  real      open_can('can0')   a Linux SocketCAN raw socket. Any adapter the kernel has a driver for appears as such
                               an interface (USB adapters of the gs_usb family, PCAN, a board's own controller).
  twin      pair()             two ends of a local datagram socket pair; the far end is a SimSegment holding the
                               simulated drive units.

Either way one read gives one frame in the kernel's own layout, `struct can_frame` (linux/can.h): the id as 32 bits
with its three flag bits (extended 0x80000000, remote 0x40000000, error 0x20000000), the data length, three unused
bytes, eight data bytes: 16 bytes, native byte order. Nothing above this file can tell which of the two it has.

What still differs, and cannot be made the same without a CAN interface: arbitration and bit timing (a frame here
takes no time on the wire), the bus's own error handling (error frames, bus-off) and a transmit queue that fills
when no node acknowledges. The last two are COUNTED here (`errors`, `tx_failed`), never raised: a link finds a dead
bus by its drive unit not answering, the same way it finds a dead drive unit.

Frames are (can_id, data) pairs with a standard 11-bit id, as in control_can_motor.
"""
import socket
import struct

CAN_FRAME = struct.Struct('=IB3x8s')       # linux/can.h: can_id, len, __pad, __res0, len8_dlc, data[8]
EFF_FLAG, RTR_FLAG, ERR_FLAG = 0x80000000, 0x40000000, 0x20000000
SFF_MASK = 0x7FF


def pack(frame):
    """(can_id, data) -> the 16 bytes of a struct can_frame. Refuses what is not a standard data frame."""
    can_id, data = frame
    if isinstance(can_id, bool) or not isinstance(can_id, int) or not 0 <= can_id <= SFF_MASK:
        raise ValueError('CAN id %r is not a standard 11-bit id' % (can_id,))
    data = bytes(data)
    if len(data) > 8:
        raise ValueError('a Classic CAN frame carries at most 8 data bytes (got %d)' % len(data))
    return CAN_FRAME.pack(can_id, len(data), data.ljust(8, b'\0'))


def unpack(raw):
    """16 bytes of a struct can_frame -> (kind, (can_id, data)); kind: 'data', 'error', 'remote' or 'extended'."""
    if len(raw) != CAN_FRAME.size:
        raise ValueError('a struct can_frame is %d bytes (got %d)' % (CAN_FRAME.size, len(raw)))
    can_id, n, data = CAN_FRAME.unpack(raw)
    if n > 8:
        raise ValueError('a Classic CAN frame carries at most 8 data bytes (length field %d)' % n)
    kind = 'error' if can_id & ERR_FLAG else 'extended' if can_id & EFF_FLAG else 'remote' if can_id & RTR_FLAG else 'data'
    return kind, (can_id & (SFF_MASK if kind == 'data' else 0x1FFFFFFF), data[:n])


class SocketBus:
    """A bus behind a socket that gives one struct can_frame per read. Never blocks.

      send(frame)   -> True if the socket took it; False (and tx_failed counted) if it could not
      recv()        -> the data frames that have arrived, in order
      errors        error frames seen (the controller's own report of bus trouble)
      skipped       remote and extended frames seen: not of this protocol, not passed on"""

    def __init__(self, sock, name=''):
        sock.setblocking(False)
        self.sock, self.name = sock, name
        self.sent = self.received = self.tx_failed = self.errors = self.skipped = 0
        self.last_error = ''

    def send(self, frame):
        raw = pack(frame)
        try:
            self.sock.send(raw)
        except OSError as exc:              # the queue is full (nothing acknowledges), the interface is down, ...
            self.tx_failed += 1
            self.last_error = '%s: %s' % (type(exc).__name__, exc)
            return False
        self.sent += 1
        return True

    def recv(self):
        out = []
        while True:
            try:
                raw = self.sock.recv(CAN_FRAME.size)
            except BlockingIOError:
                return out
            except OSError as exc:
                self.last_error = '%s: %s' % (type(exc).__name__, exc)
                return out
            if not raw:
                return out
            kind, frame = unpack(raw)
            if kind == 'data':
                self.received += 1
                out.append(frame)
            elif kind == 'error':
                self.errors += 1
            else:
                self.skipped += 1

    def close(self):
        self.sock.close()

    def counts(self):
        return dict(name=self.name, sent=self.sent, received=self.received, tx_failed=self.tx_failed, errors=self.errors,
                    skipped=self.skipped, last_error=self.last_error)


def open_can(interface):
    """The bus of a real CAN interface (SocketCAN raw socket). The interface, its bit rate (1 Mbit/s for these
    drive units) and bringing it up are the machine's set-up, done outside this module."""
    sock = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
    try:
        sock.bind((interface,))
    except OSError:
        sock.close()
        raise
    return SocketBus(sock, interface)


def pair():
    """-> (the gateway's end, the far end): a local datagram socket pair, one frame per datagram."""
    a, b = socket.socketpair(socket.AF_UNIX, socket.SOCK_DGRAM)
    return SocketBus(a, 'twin'), SocketBus(b, 'twin-far-end')


class SimSegment:
    """The far end of a twin bus: the simulated drive units wired to it. Every drive unit sees every frame, as on a real bus.

      pump(seconds)   read what the gateway sent, let each drive unit answer, then let that much time pass
      unplug(node) / plug(node)   a drive unit that is off the bus neither hears nor answers (it still moves)"""

    def __init__(self, bus, drive_units):
        nodes = [j.node for j in drive_units]
        if len(set(nodes)) != len(nodes):
            raise ValueError('two drive units on one bus have the same node id (%s)' % sorted(nodes))
        self.bus, self.drive_units, self.off = bus, list(drive_units), set()

    def unplug(self, node):
        self.off.add(node)

    def plug(self, node):
        self.off.discard(node)

    def pump(self, seconds):
        for frame in self.bus.recv():
            for j in self.drive_units:
                if j.node not in self.off:
                    for back in j.send(frame):
                        self.bus.send(back)
        for j in self.drive_units:
            for back in j.advance(seconds):
                if j.node not in self.off:
                    self.bus.send(back)
