#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
import importlib.machinery
import importlib.util
from pathlib import Path
from unittest.mock import patch
import tempfile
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
            {"id":42,"info":{"props":{"api.bluez5.codec":"lhdc"}}}]}
        with patch.object(m,"discover",return_value=[card]), \
                patch.object(m,"supported",return_value=False), \
                patch.object(m,"run") as run:
            with self.assertRaises(m.ControlError):
                m.set_rate("test","800")
            run.assert_not_called()

    def test_independent_saved_rates(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(m, "state_path", return_value=Path(directory)/"rates.json"):
            m.remember_rate("a", "lhdc", "adaptive")
            m.remember_rate("a", "ldac", "660")
            m.remember_rate("b", "lhdc", "800")
            data = m.load_rates()
            self.assertEqual(m.saved_rate(data, "a", "lhdc"), "adaptive")
            self.assertEqual(m.saved_rate(data, "a", "ldac"), "660")
            self.assertEqual(m.saved_rate(data, "b", "lhdc"), "800")
            self.assertIsNone(m.saved_rate(data, "b", "ldac"))

    def test_restore_saved_ldac(self):
        card = {"name":"a"}
        with patch.object(m, "rate_codec", return_value="ldac"), \
                patch.object(m, "apply_rate") as apply, \
                patch.object(m, "remember_rate") as remember:
            m.restore_rate(card, {"a":{"ldac":"990","lhdc":"adaptive"}})
            apply.assert_called_once_with("a","ldac","990")
            remember.assert_not_called()

    def test_save_only_after_confirmed_request(self):
        with patch.object(m, "discover", return_value=[{"name":"a","label":"Headphones"}]), \
                patch.object(m, "rate_codec", return_value="ldac"), \
                patch.object(m, "apply_rate", side_effect=m.ControlError("failed")), \
                patch.object(m, "remember_rate") as remember:
            with self.assertRaises(m.ControlError):
                m.set_rate("a","660")
            remember.assert_not_called()

    def test_profile_switch_verifies_actual_codec_despite_stale_profile(self):
        def card(profile, node_id, codec):
            return {"name":"a", "label":"Headphones", "active_profile":profile,
                    "profiles":{"a2dp-sink-sbc":{"available":"yes"},
                                "a2dp-sink-ldac":{"available":"yes"},
                                "a2dp-sink":{"available":"yes", "description":"High Fidelity Playback (A2DP Sink, codec LHDC v5)"}},
                    "nodes":[{"id":node_id, "info":{"props":{"api.bluez5.codec":codec}}}]}
        # The reported profile alone must not short-circuit the request.
        old = card("a2dp-sink-sbc", 42, "ldac")
        pending = card("a2dp-sink-sbc", 43, "lhdc_v5")
        # Conversely, a confirmed SBC sink must not be rejected merely because
        # Pulse still reports the old LDAC profile.
        ready = card("a2dp-sink-ldac", 44, "sbc")
        self.assertEqual(m.active_profile(old), "a2dp-sink-ldac")
        self.assertEqual(m.active_profile(pending), "a2dp-sink")
        self.assertEqual(m.active_profile(ready), "a2dp-sink-sbc")
        with patch.object(m, "discover", side_effect=[[old], [pending], [ready]]), \
                patch.object(m, "rate_codec", return_value=None), \
                patch.object(m, "run") as run, \
                patch.object(m.time, "sleep"), \
                patch.object(m, "restore_rate") as restore:
            m.set_codec("a", "a2dp-sink-sbc")
            run.assert_called_once_with("pactl", "set-card-profile", "a", "a2dp-sink-sbc")
            restore.assert_called_once_with(ready)

    def test_profile_codec_does_not_confuse_sbc_xq(self):
        self.assertIsNone(m.profile_codec("a2dp-sink-sbc_xq", {}))
        self.assertIsNone(m.profile_codec("a2dp-sink", {"description":"High Fidelity Playback (A2DP Sink, codec SBC-XQ)"}))
        self.assertEqual(m.profile_codec("a2dp-sink", {"description":"High Fidelity Playback (A2DP Sink, codec LDAC)"}), "ldac")

    def test_ldac_indices(self):
        self.assertEqual(m.LDAC_RATES, {"adaptive":-1,"330":2,"660":1,"990":0})

    def test_encoded_bitrate(self):
        self.assertEqual(m.parse_encoded_bps('String "lhdc4linux.encoded-bps"\n Int 803200'), 803200)
        self.assertEqual(m.parse_encoded_bps('String "lhdc4linux.encoded-bps"\n Int 0'), 0)
        self.assertIsNone(m.parse_encoded_bps('String "unrelated"\n Int 800000'))
        self.assertIsNone(m.parse_encoded_bps('String "lhdc4linux.encoded-bps"\n Int -1'))
        self.assertEqual(m.bitrate_text(803200), "Encoded bitrate: 803.2 kbps")

if __name__ == "__main__":
    unittest.main()
