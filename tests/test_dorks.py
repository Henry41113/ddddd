"""Dorks : contenu des requêtes et parité serveur (Python) / mode autonome (engine.js)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.sources import dorks  # noqa: E402

# (méthode Python, méthode JS, arguments) : chaque cas est rejoué des deux côtés
CASES = [
    ("for_username", "username", ["jdupont75"]),
    ("for_username", "username", ["@jdupont75"]),
    ("for_email", "email", ["Jean.Dupont@Gmail.com", True]),
    ("for_email", "email", ["contact@ovh.fr", False]),
    ("for_email", "email", ["abc@free.fr", True]),
    ("for_phone", "phone", ["0612345678"]),
    ("for_phone_intl", "phoneIntl", ["+447911123456"]),
    ("for_person", "person", ["Jean Dupont", None]),
    ("for_person", "person", ["Marie Claire Martin", "2A"]),
    ("for_person", "person", ['Jean "Johnny" Dupont', "33"]),
    ("for_company", "company", ["Boulangerie Paul", "59"]),
    ("for_company", "company", ["OVH", ""]),
    ("for_siren", "siren", ["424761419"]),
    ("for_siren", "siren", ["42476141900045"]),
    ("for_address", "address", ["8 Boulevard du Port", "Amiens", "80000"]),
    ("for_address", "address", ["Amiens", "Amiens", "80000"]),
    ("for_ip", "ip", ["91.198.174.192"]),
    ("for_domain", "domain", ["Example.FR"]),
]


def _norm(c):
    if c is None:
        return None
    return {"module": c["module"], "source": c["source"], "title": c["title"], "level": c.get("level"), "items": c["items"]}


def test_tva_number():
    # clé TVA = (12 + 3 × (SIREN mod 97)) mod 97
    assert dorks.tva_number("424761419") == "FR22424761419"
    assert dorks.tva_number("000000000") == "FR12000000000"


def test_swap_name_and_quotes():
    assert dorks.swap_name("Jean Dupont") == "Dupont Jean"
    assert dorks.swap_name("Marie Claire Martin") == "Martin Marie Claire"
    c = dorks.for_person('Jean "Johnny" Dupont')
    assert all(it["value"].count('"') % 2 == 0 for it in c["items"])  # guillemets toujours appariés


def test_phone_variants():
    v = dorks.phone_variants("0612345678")
    assert "06 12 34 56 78" in v and "+33612345678" in v and "06.12.34.56.78" in v


def test_phone_queries_stay_short():
    # Google ignore les mots au-delà de 32 : les requêtes combinées utilisent 3 écritures seulement
    for it in dorks.for_phone("0612345678")["items"][1:]:
        assert it["value"].count('"0') + it["value"].count('"+') <= 3


def test_zone_only_with_known_department():
    labels = [i["label"] for i in dorks.for_person("Jean Dupont", "33")["items"]]
    assert "Zone : Gironde (33)" in labels
    assert not any(l.startswith("Zone") for l in (i["label"] for i in dorks.for_person("Jean Dupont", "")["items"]))
    assert not any(l.startswith("Zone") for l in (i["label"] for i in dorks.for_person("Jean Dupont", "999")["items"]))


def test_email_pro_vs_webmail():
    pro = [i["label"] for i in dorks.for_email("contact@ovh.fr", webmail=False)["items"]]
    web = [i["label"] for i in dorks.for_email("contact@gmail.com", webmail=True)["items"]]
    assert "Autres adresses du domaine" in pro and "Autres adresses du domaine" not in web


def test_address_skips_municipality():
    assert dorks.for_address("Amiens", "Amiens", "80000") is None
    assert dorks.for_address("8 Boulevard du Port", "Amiens", "80000") is not None


def test_links_open_the_same_query():
    for meth, _, args in CASES:
        c = getattr(dorks, meth)(*args)
        if c is None:
            continue
        assert c["module"] == "dorks" and c["level"] == "dim"
        for it in c["items"]:
            assert it["links"], it
            for ln in it["links"]:
                u = urlparse(ln["url"])
                assert u.scheme == "https"
                assert parse_qs(u.query)["q"][0] == it["value"], (ln["label"], it["label"])


def test_bing_only_for_ip_operator():
    it = next(i for i in dorks.for_ip("1.2.3.4")["items"] if i["value"] == "ip:1.2.3.4")
    assert [ln["label"] for ln in it["links"]] == ["Bing"]


NODE_HARNESS = r"""
const fs = require('fs');
globalThis.window = globalThis;
eval(fs.readFileSync(process.argv[1], 'utf8'));
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const out = cases.map(([m, args]) => {
  const c = window.OsintEngine.dorks[m](...args.map(a => (a === null ? undefined : a)));
  return c ? { module: c.module, source: c.source, title: c.title, level: c.level, items: c.items } : null;
});
process.stdout.write(JSON.stringify(out));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js absent")
def test_parity_with_engine_js():
    engine = ROOT / "app" / "static" / "engine.js"
    payload = json.dumps([[js, args] for _, js, args in CASES])
    res = subprocess.run(["node", "-e", NODE_HARNESS, str(engine)], input=payload, capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    js_cards = json.loads(res.stdout)
    for (meth, js, args), js_card in zip(CASES, js_cards):
        py_card = _norm(getattr(dorks, meth)(*args))
        assert py_card == js_card, f"{meth}{tuple(args)} diffère de DORKS.{js}"
