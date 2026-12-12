from pathlib import Path
import runpy
import unittest
from unittest.mock import Mock,patch

v=runpy.run_path(str(Path(__file__).resolve().parents[3]/'firmware/md1/voice.py'))


class Handset(unittest.TestCase):
    def setUp(self):
        with patch.dict(v['Voice'].__init__.__globals__,Route=Mock()):
            self.voice=v['Voice'](None,1001)
        self.voice.send=Mock()
        self.voice.pump=Mock()

    def test_audio_edges(self):
        for state in (False,True,True,False,False):
            self.voice.set_active(state)
        self.voice.route.start.assert_called_once()
        self.voice.route.stop.assert_called_once()
        on,off=[c.args[0] for c in self.voice.send.call_args_list]
        self.assertEqual((len(on),v['parse'](on)[0]),(150,0x2f20))
        self.assertEqual(off,v['mailbox'](0x2f21))

    def test_no_ack_unwinds(self):
        self.voice.pump.side_effect=[None,TimeoutError(),TimeoutError()]
        with self.assertRaises(TimeoutError):
            self.voice.set_active(True)
        self.assertFalse(self.voice.active)
        self.voice.route.stop.assert_called_once()

    def test_busy_codec(self):
        self.voice.route.start.side_effect=RuntimeError()
        with self.assertRaises(RuntimeError):
            self.voice.set_active(True)
        self.voice.send.assert_not_called()
        self.voice.route.stop.assert_called_once()

    def test_restore_retries_and_releases_desktop_on_failure(self):
        from tempfile import TemporaryDirectory
        import json
        with TemporaryDirectory() as tmp:
            directory=Path(tmp)
            marker=directory/'voice.json'
            marker.write_text(json.dumps(dict(values={'one':'off','two':'on'},sinks=['internal'])))
            mixer=Mock(side_effect=[OSError(),None])
            pulse=Mock()
            with patch.dict(v['restore'].__globals__,amixer=mixer,pulse=pulse):
                with self.assertRaises(RuntimeError):
                    v['restore'](directory,1001)
                self.assertTrue(marker.exists())
                self.assertEqual(mixer.call_count,2)
                pulse.assert_called_once_with(1001,'suspend-sink','internal','0')
                mixer.side_effect=None
                v['restore'](directory,1001)
                self.assertFalse(marker.exists())
                v['restore'](directory,1001)
                self.assertEqual(mixer.call_count,4)
