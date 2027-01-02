"""Check that every AVIF/WebP pair keeps transparency where the WebP is transparent."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
LEGAL_PAGES = ('impressum.html', 'datenschutz.html', 'legal-notice.html', 'privacy.html')


def webp_has_transparency(path: Path) -> bool:
    """Read the WebP alpha flag from the container without external packages."""
    data = path.read_bytes()
    if data[:4] != b'RIFF' or data[8:12] != b'WEBP':
        return False
    kind = data[12:16]
    if kind == b'VP8X':
        return bool(data[20] & 0x10)
    if kind == b'VP8L':
        bits = int.from_bytes(data[21:25], 'little')
        return bool((bits >> 28) & 1)
    return False


def avif_has_alpha(path: Path) -> bool:
    """AVIF stores an alpha auxiliary item with an auxC URN containing auxiliary:alpha."""
    data = path.read_bytes()
    return b'auxiliary:alpha' in data or (b'auxiliary' in data and b'alpha' in data)


class ImageTransparencyTests(unittest.TestCase):
    def test_every_avif_webp_pair_preserves_webp_transparency(self):
        pairs = []
        for webp in sorted(ROOT.rglob('*.webp')):
            if '.git' in webp.parts:
                continue
            avif = webp.with_suffix('.avif')
            if avif.is_file():
                pairs.append((webp, avif))
        self.assertTrue(pairs, 'no AVIF/WebP pairs found')
        for webp, avif in pairs:
            with self.subTest(webp=webp.relative_to(ROOT)):
                if webp_has_transparency(webp):
                    self.assertTrue(
                        avif_has_alpha(avif),
                        f'{webp.relative_to(ROOT)} is transparent but {avif.relative_to(ROOT)} is opaque')

    def test_penguin_pages_use_transparent_webp_without_opaque_avif_source(self):
        self.assertTrue(webp_has_transparency(ROOT / 'assets/tux-sitzend.webp'))
        self.assertFalse((ROOT / 'assets/tux-sitzend.avif').exists())
        for name in LEGAL_PAGES:
            html = (ROOT / name).read_text(encoding='utf-8')
            self.assertNotIn('tux-sitzend.avif', html, name)
            self.assertIn('assets/tux-sitzend.webp', html, name)


if __name__ == '__main__':
    unittest.main()
