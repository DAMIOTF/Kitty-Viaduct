"""Offline tests for the GUI's file formats. No display required."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'kitty'))
import artwork
import settings


class SettingsTests(unittest.TestCase):
    def test_hover_color_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / 'kitty.conf'
            source = settings.CONF.read_text()
            conf.write_text(source)
            with patch.object(settings, 'CONF', conf):
                settings.save_config(source, {'close_hover': '#fabcde'}, ['user'], 'Studio')
                saved = conf.read_text()
                self.assertEqual(settings.parse(saved)['close_hover'], '#fabcde')
                self.assertEqual(saved.count('# viaduct-close '), 1)
                self.assertIn('# viaduct-name Studio', saved)
                self.assertIn('# viaduct-hide user', saved)
                self.assertIn('map ctrl+shift+t ', saved)
                with self.assertRaises(ValueError):
                    settings.save_config(source, {'close_hover': '#ffffff'}, [], 'Old')

    def test_defaults(self):
        values = settings.parse(settings.CONF.read_text())
        for group in settings.COLORS.values():
            for key in group:
                self.assertEqual(settings.hexcolor(settings.rgba(values[key])), values[key])


class ArtworkTests(unittest.TestCase):
    def test_artwork_round_trip(self):
        source = (artwork.ROOT / 'original.ansi').read_text()
        pixels = artwork.decode(source)
        self.assertEqual(artwork.encode(pixels), source)
        pixels[0] = pixels[28] = pixels[2] = None
        self.assertEqual(artwork.decode(artwork.encode(pixels)), pixels)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'copy.png'
            artwork.save_png(path, pixels)
            self.assertEqual(artwork.load_png(path), pixels)

    def test_fill_respects_edges(self):
        pixels = [None] * (artwork.W * artwork.H)
        pixels[25] = pixels[26] = b'abc'
        artwork.fill(pixels, 25, b'def')
        self.assertEqual(pixels[25:27], [b'def', b'abc'])


if __name__ == '__main__':
    unittest.main()
