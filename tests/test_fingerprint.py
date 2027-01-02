import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import theme_fingerprint as fp


class FingerprintTests(unittest.TestCase):
    def test_approval_survives_device_renumbering_but_not_edited_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'sample').mkdir()
            palette = root / 'sample' / 'colors.toml'
            palette.write_text('background = "#111111"\n')
            sources = [('overlay', root, ('sample',), True)]
            approved = fp.fingerprint(sources)
            real_fstat = os.fstat
            real_stat = os.stat
            real_lstat = Path.lstat

            class Remounted:
                def __init__(self, info):
                    self.original = info
                    self.st_dev = info.st_dev + 1

                def __getattr__(self, name):
                    return getattr(self.original, name)

            with patch.object(fp.os, 'fstat', lambda fd: Remounted(real_fstat(fd))), \
                    patch.object(fp.os, 'stat', lambda *a, **kw: Remounted(real_stat(*a, **kw))), \
                    patch.object(Path, 'lstat', lambda path: Remounted(real_lstat(path))):
                self.assertEqual(approved, fp.fingerprint(sources))
                palette.write_text('background = "#222222"\n')
                self.assertNotEqual(approved, fp.fingerprint(sources))
