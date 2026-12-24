from importlib.util import find_spec
import json
import math
from pathlib import Path
import tempfile
from unittest import TestCase, skipUnless
from unittest.mock import patch

from poe2_atlas import character as ch, item_art, portraits, builds, service


class Character(TestCase):
    def setUp(self):
        self.data = ch.example()

    def codes(self):
        return {r['code'] for r in ch.audit(self.data, {}, {}, None)['findings']}

    def test_synthetic_standalone(self):
        self.assertEqual(self.data['audit'], service.call("build_audit", {}, builds.DEMO))
        self.assertEqual(self.codes(), {'resistance','category','unassigned','specialization'})
        self.assertFalse(self.data['art'])
        self.assertNotIn(".xml", json.dumps(self.data).lower())
        self.assertTrue(all(len(r['action']) == 2 for r in self.data['audit']['findings']))

    def test_one_hop_coordinates_and_other_classes(self):
        nodes = {str(i):dict(group=1, orbit=0, orbitIndex=i-1, name=str(i),
                             connections=[dict(id=i+1)] if i<4 else []) for i in range(1,5)}
        tree = dict(nodes=nodes, groups=[dict(nodes=[1,2,3,4], x=10,y=30)],
                    constants=dict(orbitAnglesByOrbit=[[0, math.pi/2, math.pi, 0]],orbitRadii=[10]))
        nodes["1"]["ascendancyName"] = "Other"
        rows, links = ch.layout(tree, {"2":[2]}, "Current")
        self.assertEqual(links, [[2,3]])
        self.assertEqual([(n["x"],n["y"],n["set"]) for n in rows], [(20,30,"2"),(10,40,"nearby")])

    def test_missing_tree_and_raw_save_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(ch.local_tree(dict(tree="../1_0"), root, True), ([],[],{}))
            with patch.object(item_art, "CACHE", root):
                path = Path(__file__).with_name('dual.xml')
                d = ch.inspect(path, full=True, pob=root, index=None)
                self.assertEqual(d["audit"], ch.inspect(path, pob=root, index=None))
        self.assertEqual(d["allocated"], d["audit"]["unresolved"])
        self.assertGreater(d["allocated"], 0)
        self.assertFalse(d["art"])
        self.assertNotIn("First Knife", json.dumps(d["audit"]))
        self.assertNotIn("dual.xml", json.dumps(d))
        self.assertEqual(d["gear"]["Weapon 1"]["name"], "First Knife")

    def test_categories_and_partial_support_lists(self):
        self.assertNotIn("incompatible", self.codes())
        d = self.data
        d["skills"][0]["supports"] = ["A","B","Unknown"]
        a = ch.audit(d, {"A":"speed","B":"speed"}, {("Blade of Night","A"):True,
                     ("Blade of Night","B"):False}, "fixture")
        self.assertEqual(a["support_known"], 2)
        self.assertEqual([x["detail"] for x in a["findings"] if x["code"]=="incompatible"], ["B"])
        self.assertEqual([x["detail"] for x in a["findings"] if x["code"]=="category"], ["A + B"])

    def test_duplicate_only_on_shared_set(self):
        skill = self.data["skills"][1]
        other = dict(skill, sets=["2"], source="Body Armour")
        self.data["skills"].append(other)
        self.assertNotIn("duplicate", self.codes())
        other["sets"] = ["1","2"]
        self.assertIn("duplicate", self.codes())

    def test_buff_set_requires_positive_tag_evidence(self):
        rows = self.data["skills"]
        rows[0]["tags"] = ["Attack"]
        rows[2]["tags"] = ["Buff"]
        self.assertNotIn("buff_set", self.codes())
        rows[3]["tags"] = ["Buff"]
        self.assertIn("buff_set", self.codes())
        rows[3]["tags"].append("Hit")
        self.assertNotIn("buff_set", self.codes())

    def test_other_sources_and_gear_constraints(self):
        d = self.data
        d["gear"]["Helmet"].update(mods=["Chance to Poison"], requirements={"dex":200})
        d["stats"]["SpiritUnreserved"] = -3
        d["gear"].pop("Weapon 1 Swap")
        self.assertNotIn("specialization", self.codes())
        self.assertTrue({"spirit","weapon","requirement"} <= self.codes())
        d["gear"]["Weapon 1"]["weapon"] = d["gear"]["Weapon 2"]["weapon"] = "Dagger"
        d["nodes"][1]["stats"] = ["10% increased Damage with Bows"]
        self.assertIn("weapon_type", self.codes())

    def test_definitions_and_missing_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"fake.lua").write_text('skills["One"] = {\n name = "Bolt",\n icon = "a.dds",\n'
                                         ' skillTypes = { [SkillType.Hit] = true, },\n}',encoding="utf8")
            self.assertEqual(portraits.definitions(root, {"Bolt"}), ({"Bolt":"a.dds"},{"Bolt":{"Hit"}}))
            self.assertEqual(portraits.read(root,{"../a.dds.zst":{"a":1}}, {"a"}), {})

    def test_art_allowlist(self):
        link = "https://cdn.poe2db.tw/image/Art/2DItems/Rings/Ring.webp"
        self.assertTrue(item_art.ART.fullmatch(link))
        for bad in (link+"?s=x",link.replace("/Rings","/../Rings"),link.replace(".tw/",".tw.example/")):
            self.assertIsNone(item_art.ART.fullmatch(bad))
        self.assertEqual(item_art.key(self.data["gear"]["Weapon 1"]), "wintersbite")
        self.assertEqual(item_art.key(self.data["gear"]["Weapon 2"]), "mailbreaker")

    @skipUnless(find_spec("zstandard") and find_spec("PIL"), "Needs lab extra")
    def test_broken_texture_is_optional(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            texture = "skills_1_2_BC7.dds.zst"
            (root/texture).write_bytes(b"bad")
            self.assertEqual(portraits.read(root,{texture:{"a":1}}, {"a"}), {})
