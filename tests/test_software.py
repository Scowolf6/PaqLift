"""Aucun changement sur le système hôte. Tests des décisions et des confirmations."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from catalogue import DPKG, ReadError
import market
import notices
import software as sw

STATUS = "dessin\tall\tinstalled\tinstall\t1.2\t400\tgraphics\tno\tno\tDessin\n"
PLAN = "Inst dessin [1.2] (2.0 local [all])\nConf dessin (2.0 local [all])\n"
SNAP = market.App("snap","dessin","dessin","1.2 · 12","system","stable")
FLAT = market.App("flatpak","org.demo.Draw/x86_64/stable","Dessin","1","user","flathub")
REPORT = "org.demo.Draw\tx86_64\tstable\t2.0\tflathub\t"+"a"*12+"\n"


class Updates(unittest.TestCase):
    @staticmethod
    def plan(status=STATUS,report=PLAN):
        return sw.apt_plan("dessin", lambda args:status if args[0]==DPKG else report)

    def test_single_pinned_upgrade(self):
        plan = self.plan()
        offer, signature, _, cmd = plan
        self.assertEqual((offer.app.version,offer.target),("1.2","2.0"))
        self.assertEqual(cmd[-2:],["--","dessin=2.0"])
        self.assertTrue({"--only-upgrade","--no-remove"}.issubset(cmd))
        with patch.object(sw,"apt_plan",return_value=plan):
            checked, env = sw.checked_command("upgrade-apt",signature,["dessin"])
            self.assertEqual(checked[-2:],cmd[-2:])
            self.assertIn("PAQLIFT_SOFTWARE",env)
            self.assertTrue(any(sw.GATE in arg for arg in checked))
            with self.assertRaises(ReadError):
                sw.checked_command("upgrade-apt","0"*64,["dessin"])

    def test_reject_changed_or_unsafe(self):
        for report in [PLAN+"Remv other [3]\n", PLAN+"Inst autre (1)\n",
                       PLAN.replace("2.0","1.1"), PLAN.replace("Conf dessin","Conf foo"),
                       PLAN.replace("1.2","1.1"), PLAN.replace("2.0","2=1"),""]:
            with self.assertRaises(ReadError):
                self.plan(report=report)
        for status in [STATUS.replace("\tno\tno","\tyes\tno"),STATUS.replace("\tinstall\t","\thold\t")]:
            with self.assertRaises(ReadError):
                self.plan(status=status)
        for key in ["--help","x-:amd64","./a.deb","abc=1","f;d","abc+"]:
            with self.assertRaises(ReadError):
                sw.apt_plan(key,lambda _:self.fail())
        for kind in ["apt","snap","flatpak"]:
            with self.assertRaises(ReadError):
                sw.checked_command("upgrade-"+kind,"hash",["app","other"])

    def test_snap_recheck_and_filter(self):
        core = market.App("snap","core24","core24","24 · 2",protected=True)
        offers = list(sw.snap_candidates([SNAP,core],"dessin 2.0 23 latest/stable\ncore24 24.1 35\n"))
        self.assertEqual(len(offers),1)
        with patch.object(sw,"snap_scan",return_value=offers) as scan:
            stamp,_ = sw.prepare(offers[0])
            self.assertEqual(sw.checked_command("upgrade-snap",stamp,["dessin"])[0],
                             [market.SNAP,"refresh","dessin","--revision=23"])
            scan.return_value=[]
            with self.assertRaises(ReadError):
                sw.checked_command("upgrade-snap",stamp,["dessin"])

    def test_flatpak_recheck_scope_and_revision(self):
        offer, = sw.flat_candidates([FLAT],"user",REPORT)
        self.assertFalse(list(sw.flat_candidates([FLAT],"system",REPORT)))
        self.assertFalse(list(sw.flat_candidates([FLAT],"user",REPORT.replace("flathub","newremote"))))
        with patch.object(sw,"flat_scan",return_value=[offer]), patch.object(market,"invoke",return_value="a"*64) as call:
            stamp, _ = sw.prepare(offer)
            cmd = sw.flat_command(offer)
            self.assertIn("--commit="+"a"*64,cmd)
            self.assertIn("--user",cmd)
            self.assertEqual(cmd[-1],"app/"+FLAT.key)
            call.return_value = "b"*64
            with self.assertRaises(ReadError):
                sw.activate(offer,stamp,False)
            self.assertTrue(all("update" not in args.args[0] for args in call.call_args_list))

    def test_locked_never_installs(self):
        with patch("transaction.apply") as admin, patch("market.invoke") as invoke:
            for app in [SNAP,FLAT,market.App("apt","dessin","Dessin","1.2")]:
                with self.assertRaises(ReadError):
                    sw.activate(sw.Offer(app,"2"),"hash",True)
            admin.assert_not_called()
            invoke.assert_not_called()

    def test_notification_manifest(self):
        raw = b'{"version":"7.1.0","sha256":"'+b'a'*64+b'"}'
        self.assertEqual(notices.checked_version("7.0.0",raw),"7.1.0")
        for payload in (b"{}",raw+b" "*4096,b"!",raw.replace(b'a'*64,b"url")):
            self.assertIsNone(notices.checked_version("7.0.0",payload))
        self.assertIsNone(notices.checked_version("7.1.0",raw))

    def test_under_lock(self):
        from io import StringIO
        import gate
        header = "VERSION 3\n\n"
        row = "dessin 1.2 all none < 2.0 all none /tmp/pkg.deb\n"
        configure = "dessin 2.0 all none = 2.0 all none **CONFIGURE**\n"
        stamp = sw.digest(["dessin","1.2","all","2.0"])
        self.assertTrue(gate.check_software(StringIO(header+row+configure),stamp))
        for invalid in (row+row,row+configure+configure,row.replace("2.0","2.1"),
                        row.replace("all","amd64"),row.replace("/tmp/pkg.deb","**REMOVE**"),
                        row+configure.replace("dessin","extra"),configure,""):
            self.assertFalse(gate.check_software(StringIO(header+invalid),stamp))
