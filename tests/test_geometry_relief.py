from collections import Counter
import itertools
import math
from pathlib import Path
import tempfile
import unittest
from a7_dataset import geometry_relief as g

class ReliefTests(unittest.TestCase):
    def assert_surface(self,target,family):
        vs=target["vertices_xyz"];faces=target["faces"]
        boundary=target["boundary_indices"];edges=Counter()
        self.assertTrue(all(.01<=x<=.99 and .01<=y<=.99 and 0<=z<=.26 for x,y,z in vs))
        for face in faces:
            ids=face["vertices"]
            self.assertEqual(len(set(ids)),3)
            self.assertTrue(all(0<=i<len(vs) for i in ids))
            a,b,c=[vs[i] for i in ids]
            self.assertAlmostEqual(g.xy_area(vs,ids),face["area_xy"])
            self.assertGreater(face["area_xy"],0)
            self.assertAlmostEqual(math.hypot(*face["normal_xyz"]),1.)
            self.assertGreater(face["normal_xyz"][2],0)
            self.assertLess(face["slope_rad"],math.pi/2)
            self.assertGreaterEqual(face["area_xyz"]+1e-12,face["area_xy"])
            for i,j in zip(ids,ids[1:]+ids[:1]): edges[g.edge_key(i,j)]+=1
        self.assertEqual(len(vs)-len(edges)+len(faces),1)
        self.assertEqual({k for k,v in edges.items() if v==1},
                         {g.edge_key(i,j) for i,j in zip(boundary,boundary[1:]+boundary[:1])})
        self.assertTrue(all(v in (1,2) for v in edges.values()))
        self.assertAlmostEqual(target["projected_area"],g.xy_area(vs,boundary))
        self.assertGreaterEqual(target["surface_area"]+1e-12,target["projected_area"])
        if family in g.ROCKS:
            self.assertTrue(all(vs[i][2]==0 for i in boundary))
        self.assertEqual(target["footprint"]["commands"][-1]["op"],"closePath")
        levels=[c["height"] for c in target["contours"]]
        self.assertEqual(levels,sorted(set(levels)))
        for contour in target["contours"]:
            self.assertTrue(contour["segments"])
            seen=set()
            for seg in contour["segments"]:
                a,b=seg["endpoints_xyz"]
                self.assertGreater(math.dist(a,b),g.EPS)
                key=tuple(sorted((tuple(a),tuple(b))))
                self.assertNotIn(key,seen);seen.add(key)
                # Independently check each endpoint belongs to an edge of
                # its source triangle, including interpolated height.
                tri=faces[seg["face"]]["vertices"]
                for p in (a,b):
                    self.assertAlmostEqual(p[2],contour["height"])
                    self.assertTrue(any(abs(math.dist(vs[i],p)+math.dist(p,vs[j])-math.dist(vs[i],vs[j]))<1e-9
                                        for i,j in zip(tri,tri[1:]+tri[:1])))

    def test_all_families_and_replay(self):
        self.assertEqual(len(g.FAMILIES),10)
        for family in g.FAMILIES:
            for index in range(5):
                row=g.make(family,9001,index)
                self.assertEqual(row,g.make(family,9001,index))
                self.assertEqual(row["target"],g.construct(family,row["input"]["parameters"]))
                self.assert_surface(row["target"],family)

    def test_parameter_corners(self):
        for values in itertools.product(*g.RANGES.values()):
            p=dict(zip(g.RANGES,values))
            for family in g.FAMILIES:
                self.assert_surface(g.construct(family,p),family)

    def test_contour_degeneracies(self):
        vertices=[[.1,.1,0],[.9,.1,0],[.9,.9,1],[.1,.9,1]]
        tris=[[0,1,2],[0,2,3]]
        segments=g.intersections(vertices,tris,.5)
        self.assertEqual(len(segments),2)
        self.assertEqual(len(set(map(tuple,segments[0]["endpoints_xyz"]))&
                             set(map(tuple,segments[1]["endpoints_xyz"]))),1)
        vertices[0][2]=vertices[2][2]=.5
        self.assertEqual(len(g.intersections(vertices,tris,.5)),1)
        self.assertEqual(g.intersections([[0,0,.5],[1,0,.5],[0,1,.5]],[[0,1,2]],.5),[])
        self.assertEqual(g.intersections([[0,0,.5],[1,0,0],[0,1,0]],[[0,1,2]],.5),[])

    def test_bad_parameters(self):
        p=g.make("hill",9001,0)["input"]["parameters"]
        for bad in ({**p,"height":0},{**p,"radius_x":True},{**p,"phase":float("nan")},{**p,"extra":0}):
            with self.assertRaises(ValueError): g.construct("hill",bad)
        with self.assertRaises(ValueError): g.construct("unknown",p)

    def test_corpus_and_tamper(self):
        spec={"schema":g.REQUEST,"train_seeds":[9001,9002,9003,9004],
              "validation_seeds":[9901],"per_family_per_seed":20}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"corpus"
            self.assertEqual(g.build(spec,out)["count"],1000)
            self.assertEqual(g.verify(out,"validation")["count"],200)
            (out/"validation.jsonl").unlink()
            self.assertEqual(g.verify(out,"train")["count"],800)
            with self.assertRaises(FileExistsError): g.build(spec,out)
            with (out/"train.jsonl").open("ab") as f: f.write(b"{}\n")
            with self.assertRaises(ValueError): g.verify(out,"train")
        with self.assertRaises(ValueError): g.config({**spec,"validation_seeds":[9001]})
