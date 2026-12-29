import sqlite3
import unittest
from dataclasses import replace
from pathlib import Path
from random import Random

from ranker import Person, eligible, direction, pair, pick

a = Person("a", "uni", "future", adult=True, ready=True)
b = replace(a, uid="b", history={("uni", "future"): (7, 8)})
c = replace(a, uid="c")


class Cases(unittest.TestCase):
    def test_numbers(self):
        self.assertAlmostEqual(direction(a,b), 0.80)
        self.assertAlmostEqual(pair(a,b), 0.8259179265658748)
        self.assertAlmostEqual(pair(a,b), pair(b,a))
        self.assertEqual(pick(a,[b,c],0,Random(2),0).uid, "b")

    def test_both_sides(self):
        for x in [a, replace(b,adult=False), replace(b,ready=False),
                  replace(b,avoid={"a"}), replace(b,allowed={"work"}),
                  replace(b,langs={"fr"}), replace(b,strict=True)]:
            self.assertFalse(eligible(a,x))
            self.assertFalse(eligible(x,a))

    def test_strict(self):
        x = replace(a,verified=True,strict=True)
        self.assertTrue(eligible(x,replace(c,verified=True)))
        self.assertIsNone(pick(x,[b,c],900,Random(0),1))

    def test_steer(self):
        x = replace(a, mode="more", last=("uni","future"))
        y = replace(a, mode="different", last=x.last)
        self.assertGreater(direction(x,b),direction(y,b))
        self.assertEqual(direction(replace(x,last=("any","any")),c),direction(a,c))

    def test_exploration(self):
        rejected = replace(b, adult=False)
        for seed in range(100):
            self.assertEqual(pick(a,[a,rejected,c],30,Random(seed),1),c)

    def test_wait(self):
        new = replace(b,since=20)
        self.assertEqual(pick(a,[new,c],20,Random(7),0),c)

    def test_schema(self):
        db = sqlite3.connect(":memory:", isolation_level=None)
        self.addCleanup(db.close)
        db.executescript(Path(__file__).with_name("schema.sql").read_text())
        for u in ("a","b","c"):
            db.execute("INSERT INTO person(uid,state,created_at,last_seen) VALUES(?,'ok',0,0)",(u,))

        def search(s,u):
            db.execute("""INSERT INTO search
              (sid,uid,request_id,visit_id,stage,topic,mode,languages,stages,
               strict,status,queued_at,lease_until,policy)
              VALUES (?,?,?,'v','uni','future','next',3,15,0,'held',0,30,'p')""",(s,u,s))

        search("s1","a")
        search("s2","b")
        with self.assertRaises(sqlite3.IntegrityError):
            search("s3","a")
        for r in ("r1","r2"):
            db.execute("INSERT INTO room(rid,phase,reserved_at,deadline) VALUES(?,'held',0,3)",(r,))
        db.execute("INSERT INTO seat VALUES('r1',1,'a','s1',1,NULL)")
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("UPDATE room SET phase='live',live_at=1 WHERE rid='r1'")
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("INSERT INTO seat VALUES('r2',1,'a','s1',1,NULL)")
        db.execute("INSERT INTO seat VALUES('r1',2,'b','s2',1,NULL)")
        db.execute("UPDATE room SET phase='live',live_at=1 WHERE rid='r1'")
        db.execute("INSERT INTO rating VALUES('r1','a',1,3)")
        for u in ("a","c"):
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute("INSERT INTO rating VALUES('r1',?,1,3)",(u,))
        self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
