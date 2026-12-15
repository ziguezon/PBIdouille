# -*- coding: utf-8 -*-
"""Tous les onglets sont offerts, Wireframe compris, sans fichier .dev.

    py tests\\test_onglets.py

Ne touche ni à un vrai projet ni aux réglages de l'usager.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.pop("PBIDOUILLE_DEV", None)
FIT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(FIT), str(FIT / "bidouille"), str(FIT / "bidouille" / "moteurs"),
                str(FIT / "tests")]
from _fixture import reglages_jetables               # noqa: E402

reglages_jetables("onglets")
from qtpy.QtWidgets import QApplication              # noqa: E402

qapp = QApplication.instance() or QApplication([])
import app as application                            # noqa: E402

ECRITURE = ("btn_cancel", "btn_save", "btn_group", "btn_ungroup",
            "btn_distribute", "align_host", "grp_tpl")


class Onglets(unittest.TestCase):
    def setUp(self):
        # comme une copie fraîche de GitHub : aucun marqueur .dev
        vrai = Path.exists
        p = mock.patch.object(Path, "exists", lambda s: s.name != ".dev" and vrai(s))
        p.start()
        self.addCleanup(p.stop)
        self.f = application.BidouilleWindow(charger_projet=False)
        self.addCleanup(self.f.close)

    def test_les_cinq(self):
        self.assertEqual([self.f.tabs.tabText(i) for i in range(self.f.tabs.count())],
                         ["Mesures", "Rapport", "Radiographie 🩻", "Wireframe", "ChopChop 🪓"])

    def test_tout_recharger_les_touche_tous(self):
        self.assertEqual(self.f._tabs, [self.f.tabs.widget(i) for i in range(self.f.tabs.count())])

    def test_wireframe_ecrit(self):
        w = self.f.tab_wireframe
        self.assertEqual([n for n in ECRITURE if getattr(w, n).isHidden()], [])


if __name__ == "__main__":
    unittest.main()
