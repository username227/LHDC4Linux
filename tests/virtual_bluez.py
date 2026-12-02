#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Minimal BlueZ D-Bus peer for the isolated integration test.
Not a Bluetooth controller or a replacement for real radio testing.
"""
import faulthandler
import json
import os
from pathlib import Path
import socket
import sys

import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

BLUEZ = "org.bluez"
OM = "org.freedesktop.DBus.ObjectManager"
PROPS = "org.freedesktop.DBus.Properties"
ADAPTER = BLUEZ + ".Adapter1"
DEVICE = BLUEZ + ".Device1"
MEDIA = BLUEZ + ".Media1"
ENDPOINT = BLUEZ + ".MediaEndpoint1"
TRANSPORT = BLUEZ + ".MediaTransport1"
PROFILE = BLUEZ + ".ProfileManager1"
SOURCE = "0000110a-0000-1000-8000-00805f9b34fb"
SINK = "0000110b-0000-1000-8000-00805f9b34fb"
AD = "/org/bluez/hci0"
DEV = AD + "/dev_02_00_00_00_00_02"
CODECS = ("lhdc_v5", "ldac", "sbc")

def fail(message):
    print("fixture error:", message, file=sys.stderr, flush=True)
    loop.quit()

class Object(dbus.service.Object):
    def __init__(self, world, path, props):
        super().__init__(world.name, path)
        self.world, self.path, self.props = world, dbus.ObjectPath(path), props
        world.objects[self.path] = self

    @dbus.service.method(PROPS, in_signature="s", out_signature="a{sv}")
    def GetAll(self, interface):
        return self.props[str(interface)]

    @dbus.service.method(PROPS, in_signature="ss", out_signature="v")
    def Get(self, interface, key):
        return self.props[str(interface)][str(key)]

    @dbus.service.method(PROPS, in_signature="ssv", out_signature="")
    def Set(self, interface, key, value):
        self.change(str(interface), {str(key): value})

    @dbus.service.signal(PROPS, signature="sa{sv}as")
    def PropertiesChanged(self, interface, changed, invalidated):
        pass

    def change(self, interface, values):
        self.props[interface].update(values)
        self.PropertiesChanged(interface, values, dbus.Array([], signature="s"))

    def remove(self):
        self.world.InterfacesRemoved(self.path, list(self.props))
        self.world.objects.pop(self.path)
        self.remove_from_connection()

class Adapter(Object):
    @dbus.service.method(MEDIA, in_signature="oa{sv}", out_signature="",
                         sender_keyword="sender")
    def RegisterApplication(self, path, options, sender=None):
        print('RegisterApplication:', repr(path), repr(sender), flush=True)
        # Do not synchronously call into WirePlumber while it is registering.
        self.world.bus.get_object(sender, path, introspect=False).GetManagedObjects(
            dbus_interface=OM, reply_handler=lambda objects:
            self.world.register(sender, objects), error_handler=fail)

    @dbus.service.method(MEDIA, in_signature="o", out_signature="")
    def UnregisterApplication(self, path):
        pass

class ProfileManager(Object):
    @dbus.service.method(PROFILE, in_signature="osa{sv}", out_signature="")
    def RegisterProfile(self, path, uuid, options):
        pass

    @dbus.service.method(PROFILE, in_signature="o", out_signature="")
    def UnregisterProfile(self, path):
        pass

class Device(Object):
    @dbus.service.method(DEVICE, in_signature="s", out_signature="")
    def ConnectProfile(self, uuid):
        # Initial connection is initiated by the fixture after registration.
        pass

class Endpoint(Object):
    def __init__(self, world, path, codec, local, properties):
        super().__init__(world, path, {ENDPOINT: properties})
        self.codec, self.local = codec, local

    @dbus.service.method(ENDPOINT, in_signature="oa{sv}", out_signature="",
                         async_callbacks=("reply", "error"))
    def SetConfiguration(self, local, properties, reply, error):
        if str(local) != self.local:
            error(dbus.exceptions.DBusException("Wrong local endpoint"))
            return
        self.world.configure(self, properties["Capabilities"], reply, error)

class Transport(Object):
    def __init__(self, world, path, endpoint, config):
        super().__init__(world, path, {TRANSPORT: {
            "Device": dbus.ObjectPath(DEV), "UUID": dbus.String(SOURCE),
            "Endpoint": dbus.ObjectPath(endpoint.path),
            "Codec": endpoint.props[ENDPOINT]["Codec"],
            "Configuration": dbus.ByteArray(bytes(config)),
            "State": dbus.String("idle"), "Delay": dbus.UInt16(100),
            "Volume": dbus.UInt16(100)}})
        self.endpoint = endpoint
        self.sock = None
        self.watch = None

    @dbus.service.method(TRANSPORT, in_signature="", out_signature="hqq")
    def Acquire(self):
        self.close_socket()
        rx, tx = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        rx.setblocking(False)
        self.sock = rx
        self.watch = GLib.io_add_watch(rx.fileno(), GLib.PRIORITY_DEFAULT,
            GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self.drain)
        fd = dbus.types.UnixFd(tx.fileno())
        tx.close()
        self.change(TRANSPORT, {"State": dbus.String("active")})
        return fd, dbus.UInt16(1000), dbus.UInt16(1000)

    @dbus.service.method(TRANSPORT, in_signature="", out_signature="hqq")
    def TryAcquire(self):
        return self.Acquire()

    @dbus.service.method(TRANSPORT, in_signature="", out_signature="")
    def Release(self):
        self.close_socket()
        self.change(TRANSPORT, {"State": dbus.String("idle")})

    def drain(self, fd, condition):
        try:
            for _ in range(128):
                packet = self.sock.recv(8192)
                if not packet:
                    self.watch = None
                    return False
                self.world.packet(self.endpoint.codec, packet)
        except BlockingIOError:
            pass
        except OSError as e:
            print("transport socket:", e, file=sys.stderr)
            self.watch = None
            return False
        if condition & (GLib.IO_HUP | GLib.IO_ERR):
            self.watch = None
            return False
        return True

    def close_socket(self):
        if self.watch is not None:
            GLib.source_remove(self.watch)
            self.watch = None
        if self.sock is not None:
            self.sock.close()
            self.sock = None

    def remove(self):
        self.close_socket()
        super().remove()

class World(dbus.service.Object):
    def __init__(self, bus, stats):
        self.bus = bus
        self.name = dbus.service.BusName(BLUEZ, bus, do_not_queue=True)
        super().__init__(self.name, "/")
        self.objects = {}
        self.stats = Path(stats)
        self.metrics = {}
        self.endpoints = {}
        self.transport = None
        self.serial = 0
        self.sender = None
        self.busy = False
        ProfileManager(self, "/org/bluez", {PROFILE: {}})
        Adapter(self, AD, {ADAPTER: {
            "Address": dbus.String("02:00:00:00:00:01"),
            "Alias": dbus.String("Virtual adapter"), "Name": dbus.String("Virtual adapter"),
            "Powered": dbus.Boolean(True), "UUIDs": dbus.Array([SOURCE], signature="s")},
            MEDIA: {"SupportedUUIDs": dbus.Array([SOURCE], signature="s")}})
        self.device = Device(self, DEV, {DEVICE: {
            "Adapter": dbus.ObjectPath(AD),
            "Address": dbus.String("02:00:00:00:00:02"),
            "AddressType": dbus.String("public"),
            "Alias": dbus.String("LHDC4Linux virtual headphones"),
            "Name": dbus.String("LHDC4Linux virtual headphones"),
            "Icon": dbus.String("audio-headphones"),
            "Class": dbus.UInt32(0x240404),
            "Paired": dbus.Boolean(True), "Trusted": dbus.Boolean(True),
            "Blocked": dbus.Boolean(False), "Connected": dbus.Boolean(False),
            "ServicesResolved": dbus.Boolean(False),
            "UUIDs": dbus.Array([SINK], signature="s")}})
        GLib.timeout_add(200, self.publish_stats)

    @dbus.service.method(OM, in_signature="", out_signature="a{oa{sa{sv}}}")
    def GetManagedObjects(self):
        print('GetManagedObjects:', list(map(str, self.objects)), flush=True)
        return dbus.Dictionary({dbus.ObjectPath(path): dbus.Dictionary({
            iface: dbus.Dictionary(props, signature='sv')
            for iface, props in obj.props.items()}, signature='sa{sv}')
            for path, obj in self.objects.items()}, signature='oa{sa{sv}}')

    @dbus.service.signal(OM, signature="oa{sa{sv}}")
    def InterfacesAdded(self, path, interfaces):
        pass

    @dbus.service.signal(OM, signature="oas")
    def InterfacesRemoved(self, path, interfaces):
        pass

    def local_call(self, path, method, args, reply, error):
        path = dbus.ObjectPath(path)
        print('Endpoint call:', method, str(path), flush=True)
        # With introspection disabled, dbus-python otherwise guesses a
        # dictionary signature from its first value (Device is ObjectPath).
        # BlueZ uses a{sv}, not a homogeneous dictionary of object paths.
        signature = {
            "SelectConfiguration": "ay",
            "SetConfiguration": "oa{sv}",
            "ClearConfiguration": "o",
        }[method]
        if method == "SetConfiguration":
            args = [args[0], dbus.Dictionary(args[1], signature="sv")]
        self.bus.call_async(self.sender, path, ENDPOINT, method,
                            signature, args, reply, error, timeout=15)

    def register(self, sender, objects):
        if self.endpoints:
            return
        found = {}
        for path, interfaces in objects.items():
            codec = str(path).rsplit("/", 1)[-1]
            p = interfaces.get(ENDPOINT, {})
            if codec in CODECS and str(p.get("UUID")) == SOURCE:
                found[codec] = (str(path), p)
        if not found:
            return  # A non-A2DP application.
        if set(found) != set(CODECS):
            fail("missing local source codecs: " + repr(sorted(set(CODECS) - set(found)))
                 + "; found: " + repr(sorted(found)))
            return
        self.sender = sender
        print('Local endpoints:', {k: x[0] for k, x in found.items()}, flush=True)
        for i, codec in enumerate(CODECS):
            local, p = found[codec]
            caps = bytearray(p["Capabilities"])
            # Synthetic peer is fixed at 48 kHz stereo for packet accounting.
            # LHDC vendor header is six bytes; sample-frequency byte follows.
            if codec == "lhdc_v5":
                caps[6] = 0x10
            elif codec == "ldac":
                caps[6] = 0x10  # LDAC 48 kHz bit
            elif codec == "sbc":
                caps[0] = (caps[0] & 0x0f) | 0x10
            ep = Endpoint(self, DEV + "/sep" + str(i+1), codec, local, {
                "Device": dbus.ObjectPath(DEV), "UUID": dbus.String(SINK),
                "Codec": p["Codec"], "Capabilities": dbus.ByteArray(bytes(caps)),
                "DelayReporting": dbus.Boolean(True)})
            self.endpoints[codec] = ep
            self.InterfacesAdded(ep.path, ep.props)
        self.device.change(DEVICE, {"Connected": dbus.Boolean(True),
                                     "ServicesResolved": dbus.Boolean(True)})
        ep = self.endpoints["lhdc_v5"]
        self.local_call(ep.local, "SelectConfiguration",
            [ep.props[ENDPOINT]["Capabilities"]],
            lambda config: self.configure(ep, config, lambda: None, fail), fail)

    def configure(self, ep, config, reply, error):
        if self.busy:
            error(dbus.exceptions.DBusException("Concurrent configuration"))
            return
        self.busy = True

        def failed(exc):
            self.busy = False
            error(exc)

        def create():
            self.serial += 1
            t = Transport(self, ep.path + "/fd" + str(self.serial), ep, config)
            self.transport = t
            self.InterfacesAdded(t.path, t.props)
            def done():
                self.busy = False
                print("configured", ep.codec, t.path, flush=True)
                reply()
            self.local_call(ep.local, "SetConfiguration",
                [dbus.ObjectPath(t.path), t.props[TRANSPORT]], done, failed)

        old = self.transport
        if old is None:
            create()
        else:
            def cleared():
                old.remove()
                self.transport = None
                create()
            self.local_call(old.endpoint.local, "ClearConfiguration",
                [dbus.ObjectPath(old.path)], cleared, failed)

    def packet(self, codec, p):
        m = self.metrics.setdefault(codec, {"packets": 0, "rates": {}, "bad": 0})
        if len(p) < 13 or p[0] >> 6 != 2 or p[1] & 127 != 96:
            m["bad"] += 1
            return
        m["packets"] += 1
        if codec == "lhdc_v5":
            frames = p[12] >> 2
            header, samples = 14, 240
        elif codec == "ldac":
            frames = p[12] & 15
            header, samples = 13, 128
        else:
            return
        if not frames or len(p) <= header:
            m["bad"] += 1
            return
        rate = str((len(p)-header) * 8 * 48000 // (samples * frames))
        m["rates"][rate] = m["rates"].get(rate, 0) + 1

    def publish_stats(self):
        tmp = self.stats.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.metrics))
        os.replace(tmp, self.stats)
        return True

if __name__ == "__main__":
    # Never claim org.bluez on a real system bus.
    if (not os.environ.get("LHDC4LINUX_TEST_BUS") or
        os.environ.get("DBUS_SYSTEM_BUS_ADDRESS") != os.environ["LHDC4LINUX_TEST_BUS"] or
        os.environ.get("DBUS_SESSION_BUS_ADDRESS") != os.environ["LHDC4LINUX_TEST_BUS"]):
        sys.exit("Refusing to run outside the isolated test bus")
    faulthandler.enable()
    DBusGMainLoop(set_as_default=True)
    loop = GLib.MainLoop()
    world = World(dbus.SessionBus(), sys.argv[1])
    print("virtual BlueZ ready", flush=True)
    loop.run()
    sys.exit(1)
