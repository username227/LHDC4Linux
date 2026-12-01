#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.machinery
import importlib.util
from pathlib import Path
from unittest.mock import patch
import unittest

path = Path(__file__).resolve().parents[1] / "scripts/lhdc4linux"
loader = importlib.machinery.SourceFileLoader("controller", str(path))
spec = importlib.util.spec_from_loader(loader.name, loader)
m = importlib.util.module_from_spec(spec)
loader.exec_module(m)

class TestController(unittest.TestCase):
    def test_rates(self):
        self.assertEqual(list(m.RATES.values()), [13,1,2,3,4,5,6,7,8,9])
    def test_profiles(self):
        card = {"profiles": {"a2dp-sink": {"available":"yes"},
                 "a2dp-sink-ldac": {"available":"no"}, "off": {}}}
        self.assertEqual(list(m.profiles(card)), ["a2dp-sink"])
    def test_discover(self):
        name = "bluez_card.AA_BB_CC_DD_EE_FF"
        sink = "bluez_output.AA_BB_CC_DD_EE_FF.1"
        cards = [{"name":name, "properties":{"device.description":"Headphones"}}]
        objects = [{"id":42,"type":"PipeWire:Interface:Node","info":{"props":{
            "node.name":sink, "media.class":"Audio/Sink","api.bluez5.codec":"lhdc"},
            "params":{"PropInfo":[{"description":"LHDC4Linux bitrate"}],
                      "Props":[{"quality":13}]}}}]
        with patch.object(m,"json_run",side_effect=[cards,objects]), \
                patch.object(m,"run",return_value=sink):
            card=m.choose(m.discover())
        self.assertEqual(m.node(card)["id"],42)
        self.assertTrue(card["default"])
        self.assertTrue(m.supported(card))
        self.assertEqual(m.quality(card),13)
    def test_no_stock_write(self):
        card={"name":"test","label":"test","default":True,"nodes":[
            {"id":42,"info":{"props":{"api.bluez5.codec":"ldac"}}}]}
        with patch.object(m,"discover",return_value=[card]), \
                patch.object(m,"run") as run:
            with self.assertRaises(m.ControlError):
                m.set_rate("test","800")
            run.assert_not_called()

if __name__ == "__main__":
    unittest.main()
